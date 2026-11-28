"""Windows-specifikus rész: alacsony szintű billentyűzet-hook, SendInput,
előtérben lévő program felismerése, automatikus indítás, egypéldányos futás.

Csak a Windows saját API-jait használja (ctypes), nem telepít drivert, és
semmit nem ír a billentyűzetre.
"""

from __future__ import annotations

import ctypes
import logging
import os
import subprocess
import sys
import threading
import webbrowser
from ctypes import wintypes
from pathlib import Path
from typing import Callable

from .keys import Key

log = logging.getLogger(__name__)

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

WH_KEYBOARD_LL = 13
WM_KEYDOWN, WM_KEYUP, WM_SYSKEYDOWN, WM_SYSKEYUP = 0x0100, 0x0101, 0x0104, 0x0105
WM_QUIT = 0x0012
LLKHF_INJECTED = 0x10
INPUT_KEYBOARD = 1
KEYEVENTF_EXTENDEDKEY, KEYEVENTF_KEYUP, KEYEVENTF_UNICODE = 0x1, 0x2, 0x4
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
ERROR_ALREADY_EXISTS = 183
OUR_MARKER = 0x54525354  # "TRST" – a saját bevitt leütéseink jelölése

LRESULT = ctypes.c_ssize_t
ULONG_PTR = ctypes.c_size_t


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [("vkCode", wintypes.DWORD), ("scanCode", wintypes.DWORD),
                ("flags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", wintypes.DWORD), ("wParamL", wintypes.WORD), ("wParamH", wintypes.WORD)]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _anonymous_ = ("u",)
    _fields_ = [("type", wintypes.DWORD), ("u", _INPUTUNION)]


HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)

user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD]
user32.SetWindowsHookExW.restype = wintypes.HHOOK
user32.CallNextHookEx.argtypes = [wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
user32.CallNextHookEx.restype = LRESULT
user32.UnhookWindowsHookEx.argtypes = [wintypes.HHOOK]
user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
user32.PostThreadMessageW.argtypes = [wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
user32.SendInput.restype = wintypes.UINT
user32.MapVirtualKeyW.argtypes = [wintypes.UINT, wintypes.UINT]
user32.MapVirtualKeyW.restype = wintypes.UINT
user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
kernel32.GetModuleHandleW.restype = wintypes.HMODULE
kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                                ctypes.POINTER(wintypes.DWORD)]
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
kernel32.CreateMutexW.restype = wintypes.HANDLE
kernel32.GetCurrentThreadId.restype = wintypes.DWORD

EXTENDED_VKS = {0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x2C, 0x2D, 0x2E,
                0x5B, 0x5C, 0x5D, 0xA3, 0xA5, 0x6F, 0x90}


class WinPlatform:
    name = "windows"
    supports_hook = True

    def __init__(self) -> None:
        self._hook = None
        self._proc = None
        self._thread: threading.Thread | None = None
        self._thread_id = 0
        self._handler: Callable[[int, bool], bool] | None = None
        self._mutex = None

    # ----- hook -----------------------------------------------------------------
    def start_hook(self, handler: Callable[[int, bool], bool]) -> None:
        self._handler = handler
        ready = threading.Event()
        self._thread = threading.Thread(target=self._hook_loop, args=(ready,), name="kbd-hook", daemon=True)
        self._thread.start()
        ready.wait(5)
        if not self._hook:
            raise OSError("A billentyűzet-hook telepítése nem sikerült.")

    def _hook_loop(self, ready: threading.Event) -> None:
        self._thread_id = kernel32.GetCurrentThreadId()

        def proc(n_code, w_param, l_param):
            try:
                if n_code == 0:
                    kb = ctypes.cast(l_param, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
                    if not (kb.flags & LLKHF_INJECTED) and self._handler is not None:
                        down = w_param in (WM_KEYDOWN, WM_SYSKEYDOWN)
                        if self._handler(int(kb.vkCode), down):
                            return 1
            except Exception:  # a hookban soha nem szabad kivételt dobni
                log.exception("Hiba a billentyűzet-hookban")
            return user32.CallNextHookEx(None, n_code, w_param, l_param)

        self._proc = HOOKPROC(proc)  # hivatkozást kell tartani, különben a GC törli
        self._hook = user32.SetWindowsHookExW(WH_KEYBOARD_LL, self._proc, kernel32.GetModuleHandleW(None), 0)
        ready.set()
        if not self._hook:
            log.error("SetWindowsHookExW hiba: %s", ctypes.get_last_error())
            return
        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))
        user32.UnhookWindowsHookEx(self._hook)
        self._hook = None

    def stop_hook(self) -> None:
        if self._thread_id:
            user32.PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0)
        if self._thread:
            self._thread.join(2)

    # ----- kimenet --------------------------------------------------------------
    def _send(self, inputs: list[INPUT]) -> None:
        arr = (INPUT * len(inputs))(*inputs)
        user32.SendInput(len(inputs), arr, ctypes.sizeof(INPUT))

    def _key_input(self, vk: int, down: bool, extended: bool) -> INPUT:
        flags = (0 if down else KEYEVENTF_KEYUP) | (KEYEVENTF_EXTENDEDKEY if extended else 0)
        scan = user32.MapVirtualKeyW(vk, 0) & 0xFF
        inp = INPUT(type=INPUT_KEYBOARD)
        inp.ki = KEYBDINPUT(wVk=vk, wScan=scan, dwFlags=flags, time=0, dwExtraInfo=OUR_MARKER)
        return inp

    def send_key(self, key: Key, down: bool) -> None:
        if key.vk is not None:
            self._send([self._key_input(key.vk, down, key.extended or key.vk in EXTENDED_VKS)])

    def send_vk(self, vk: int, down: bool) -> None:
        self._send([self._key_input(vk, down, vk in EXTENDED_VKS)])

    def send_text(self, text: str) -> None:
        data = text.replace("\r\n", "\n").encode("utf-16-le")
        inputs = []
        for i in range(0, len(data), 2):
            unit = int.from_bytes(data[i:i + 2], "little")
            if unit == 0x0A:  # új sor -> Enter
                inputs += [self._key_input(0x0D, True, False), self._key_input(0x0D, False, False)]
                continue
            for up in (False, True):
                inp = INPUT(type=INPUT_KEYBOARD)
                inp.ki = KEYBDINPUT(wVk=0, wScan=unit, time=0, dwExtraInfo=OUR_MARKER,
                                    dwFlags=KEYEVENTF_UNICODE | (KEYEVENTF_KEYUP if up else 0))
                inputs.append(inp)
        if inputs:
            self._send(inputs)

    # ----- aktív program --------------------------------------------------------
    def foreground_exe(self) -> str | None:
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return None
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        h = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
        if not h:
            return None  # pl. rendszergazdaként vagy védetten futó folyamat
        try:
            buf = ctypes.create_unicode_buffer(1024)
            size = wintypes.DWORD(len(buf))
            if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
                return os.path.basename(buf.value)
            return None
        finally:
            kernel32.CloseHandle(h)

    # ----- indítás --------------------------------------------------------------
    def open_target(self, kind: str, target: str, args: str = "") -> None:
        target = os.path.expandvars(target.strip().strip('"'))
        if kind == "url":
            if "://" not in target:
                target = "https://" + target
            webbrowser.open(target)
        elif kind == "folder":
            os.startfile(target)  # type: ignore[attr-defined]
        else:
            if args.strip():
                cwd = os.path.dirname(target) or None
                subprocess.Popen(f'"{target}" {args}', cwd=cwd if cwd and os.path.isdir(cwd) else None)
            else:
                os.startfile(target)  # type: ignore[attr-defined]  (parancsikon, .exe, dokumentum is jó)

    # ----- egyebek --------------------------------------------------------------
    def single_instance(self, name: str = "TrustGXT833App") -> bool:
        self._mutex = kernel32.CreateMutexW(None, False, f"Local\\{name}")
        return ctypes.get_last_error() != ERROR_ALREADY_EXISTS

    _RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
    _RUN_NAME = "TrustGXT833"

    @staticmethod
    def _launch_command() -> str:
        if getattr(sys, "frozen", False):  # PyInstaller .exe
            return f'"{sys.executable}" --tray'
        exe = Path(sys.executable)
        pyw = exe.with_name("pythonw.exe")
        main = Path(__file__).resolve().parent.parent / "main.py"
        return f'"{pyw if pyw.exists() else exe}" "{main}" --tray'

    def get_autostart(self) -> bool:
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, self._RUN_KEY) as k:
                winreg.QueryValueEx(k, self._RUN_NAME)
                return True
        except OSError:
            return False

    def set_autostart(self, on: bool) -> None:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, self._RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
            if on:
                winreg.SetValueEx(k, self._RUN_NAME, 0, winreg.REG_SZ, self._launch_command())
            else:
                try:
                    winreg.DeleteValue(k, self._RUN_NAME)
                except FileNotFoundError:
                    pass

    @staticmethod
    def is_admin() -> bool:
        try:
            return bool(ctypes.windll.shell32.IsUserAnAdmin())
        except Exception:
            return False
