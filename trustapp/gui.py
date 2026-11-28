"""Magyar nyelvű, sötét témájú felület (tkinter)."""

from __future__ import annotations

import copy
import logging
import os
import re
import subprocess
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk
from typing import Any, Callable

from .actions import STEP_TYPES, describe_step
from .app import AppController
from .config import DEFAULT_PROFILE, new_profile
from .hotkeys import HotkeyError, parse_hotkey, try_parse
from .keys import KEY_BY_ID, KEYS, NONE_TARGET, REMAP_TARGETS, label_of
from .led_help import LED_HELP

log = logging.getLogger(__name__)

# ----- színek ---------------------------------------------------------------
BG = "#1b1d22"
PANEL = "#24272e"
FIELD = "#2e323b"
FG = "#e8e8ea"
MUTED = "#9aa0aa"
ACCENT = "#3d8bfd"
KEY = "#353943"
KEY_EDGE = "#4a4f5b"
REMAPPED = "#2a62c9"
DISABLED = "#a33a3a"
BLOCKED = "#8a5a12"
HOTKEY = "#2f8f6b"
SELECT = "#ffd166"
OK_GREEN = "#2fae6e"

UNIT = 46
PAD = 14


def setup_style(root: tk.Tk) -> None:
    root.configure(bg=BG)
    st = ttk.Style(root)
    st.theme_use("clam")
    st.configure(".", background=BG, foreground=FG, fieldbackground=FIELD, bordercolor=KEY_EDGE,
                 lightcolor=PANEL, darkcolor=PANEL, troughcolor=PANEL, focuscolor=ACCENT,
                 font=("Segoe UI", 10))
    st.configure("TFrame", background=BG)
    st.configure("Panel.TFrame", background=PANEL)
    st.configure("TLabel", background=BG, foreground=FG)
    st.configure("Panel.TLabel", background=PANEL)
    st.configure("Muted.TLabel", foreground=MUTED)
    st.configure("PanelMuted.TLabel", background=PANEL, foreground=MUTED)
    st.configure("Title.TLabel", font=("Segoe UI", 14, "bold"))
    st.configure("H.TLabel", background=PANEL, font=("Segoe UI", 11, "bold"))
    st.configure("TButton", background=FIELD, foreground=FG, padding=(10, 4), borderwidth=1)
    st.map("TButton", background=[("active", "#3b404b"), ("disabled", PANEL)],
           foreground=[("disabled", MUTED)])
    st.configure("Accent.TButton", background=ACCENT, foreground="white")
    st.map("Accent.TButton", background=[("active", "#5a9dfd")])
    st.configure("Danger.TButton", background=DISABLED, foreground="white", font=("Segoe UI", 10, "bold"))
    st.map("Danger.TButton", background=[("active", "#c04848")])
    st.configure("Go.TButton", background=OK_GREEN, foreground="white", font=("Segoe UI", 10, "bold"))
    st.map("Go.TButton", background=[("active", "#3cc580")])
    st.configure("TCheckbutton", background=BG, foreground=FG)
    st.map("TCheckbutton", background=[("active", BG)], indicatorcolor=[("selected", ACCENT), ("!selected", FIELD)])
    st.configure("Panel.TCheckbutton", background=PANEL)
    st.map("Panel.TCheckbutton", background=[("active", PANEL)])
    st.configure("TRadiobutton", background=PANEL, foreground=FG)
    st.map("TRadiobutton", background=[("active", PANEL)], indicatorcolor=[("selected", ACCENT), ("!selected", FIELD)])
    st.configure("TEntry", fieldbackground=FIELD, foreground=FG, insertcolor=FG)
    st.configure("TSpinbox", fieldbackground=FIELD, foreground=FG, arrowcolor=FG, insertcolor=FG)
    st.configure("TCombobox", fieldbackground=FIELD, foreground=FG, arrowcolor=FG, background=FIELD)
    st.map("TCombobox", fieldbackground=[("readonly", FIELD)], foreground=[("readonly", FG)],
           selectbackground=[("readonly", FIELD)], selectforeground=[("readonly", FG)])
    root.option_add("*TCombobox*Listbox.background", FIELD)
    root.option_add("*TCombobox*Listbox.foreground", FG)
    root.option_add("*TCombobox*Listbox.selectBackground", ACCENT)
    st.configure("TNotebook", background=BG, borderwidth=0)
    st.configure("TNotebook.Tab", background=PANEL, foreground=MUTED, padding=(14, 6))
    st.map("TNotebook.Tab", background=[("selected", FIELD)], foreground=[("selected", FG)])
    st.configure("Treeview", background=PANEL, fieldbackground=PANEL, foreground=FG, rowheight=24, borderwidth=0)
    st.map("Treeview", background=[("selected", ACCENT)])
    st.configure("Treeview.Heading", background=FIELD, foreground=FG, relief="flat")
    st.configure("Vertical.TScrollbar", background=FIELD, arrowcolor=FG)


def text_widget(parent, **kw) -> tk.Text:
    return tk.Text(parent, bg=FIELD, fg=FG, insertbackground=FG, relief="flat", wrap="word",
                   selectbackground=ACCENT, font=("Segoe UI", 10), padx=8, pady=6, **kw)


def listbox_widget(parent, **kw) -> tk.Listbox:
    return tk.Listbox(parent, bg=FIELD, fg=FG, selectbackground=ACCENT, relief="flat",
                      highlightthickness=0, activestyle="none", font=("Segoe UI", 10), **kw)


# ============================================================================
class HotkeyField(ttk.Frame):
    """Szövegmező + „Felvétel” gomb gyorsbillentyűhöz."""

    def __init__(self, parent, gui: "MainWindow", value: str = "", style: str = "TFrame"):
        super().__init__(parent, style=style)
        self.gui = gui
        self.var = tk.StringVar(value=value)
        self.entry = ttk.Entry(self, textvariable=self.var, width=24)
        self.entry.pack(side="left", fill="x", expand=True)
        self.btn = ttk.Button(self, text="⏺ Felvétel", command=self.capture)
        self.btn.pack(side="left", padx=(6, 0))
        self.pretty = ttk.Label(self, text="", style="PanelMuted.TLabel" if style == "Panel.TFrame" else "Muted.TLabel")
        self.pretty.pack(side="left", padx=8)
        self.var.trace_add("write", lambda *_: self._update())
        self._update()

    def _update(self) -> None:
        hk = try_parse(self.var.get())
        self.pretty.configure(text=hk.pretty() if hk else ("hibás" if self.var.get().strip() else ""))

    def capture(self) -> None:
        if not self.gui.ctl.platform.supports_hook:
            messagebox.showinfo("Felvétel", "A felvétel csak Windowson működik. Írd be kézzel, pl.: ctrl+alt+K",
                                parent=self)
            return
        self.btn.configure(text="Nyomd le…")
        self.gui.capture_hotkey(self._got)

    def _got(self, combo: str | None) -> None:
        self.btn.configure(text="⏺ Felvétel")
        if combo:
            self.var.set(combo)

    def get(self) -> str:
        return self.var.get().strip()


# ============================================================================
class KeyboardCanvas(tk.Canvas):
    def __init__(self, parent, on_select: Callable[[str], None]):
        w = int(18.25 * UNIT + 2 * PAD)
        h = int(6.25 * UNIT + 2 * PAD)
        super().__init__(parent, width=w, height=h, bg=PANEL, highlightthickness=0)
        self.on_select = on_select
        self.selected: str | None = None
        self.items: dict[str, tuple[int, int, int]] = {}
        for k in KEYS:
            x0 = PAD + k.x * UNIT + 2
            y0 = PAD + k.y * UNIT + 2
            x1 = x0 + k.w * UNIT - 4
            y1 = y0 + UNIT - 4
            r = self.create_rectangle(x0, y0, x1, y1, fill=KEY, outline=KEY_EDGE, width=1)
            t = self.create_text((x0 + x1) / 2, (y0 + y1) / 2 - 5, text=k.label, fill=FG, font=("Segoe UI", 9))
            sub = self.create_text((x0 + x1) / 2, y1 - 9, text="", fill="#dfe8ff", font=("Segoe UI", 7))
            self.items[k.id] = (r, t, sub)
            for item in (r, t, sub):
                self.tag_bind(item, "<Button-1>", lambda _e, kid=k.id: self.on_select(kid))
                self.tag_bind(item, "<Enter>", lambda _e: self.configure(cursor="hand2"))
                self.tag_bind(item, "<Leave>", lambda _e: self.configure(cursor=""))

    def refresh(self, profile: dict[str, Any], inherited: dict[str, Any] | None) -> None:
        remaps = dict((inherited or {}).get("remaps", {}))
        remaps.update(profile.get("remaps", {}))
        hot_keys = set()
        for src in ([inherited] if inherited else []) + [profile]:
            for item in src.get("macros", []) + src.get("launchers", []):
                hk = try_parse(item.get("hotkey", ""))
                if hk:
                    hot_keys.add(hk.key)
        for kid, (r, t, sub) in self.items.items():
            fill, subtext = KEY, ""
            if kid in remaps:
                dst = remaps[kid]
                fill = DISABLED if dst == NONE_TARGET else REMAPPED
                subtext = "✕" if dst == NONE_TARGET else "→ " + label_of(dst)[:7]
            if kid in hot_keys and kid not in remaps:
                fill = HOTKEY
                subtext = "gyorsbill."
            if (kid == "CAPSLOCK" and profile.get("block_capslock")) or \
               (kid == "LWIN" and profile.get("block_win")):
                fill, subtext = BLOCKED, "tiltva"
            if kid == "FN":
                fill = "#2b2e35"
            self.itemconfigure(r, fill=fill, outline=SELECT if kid == self.selected else KEY_EDGE,
                               width=3 if kid == self.selected else 1)
            self.itemconfigure(sub, text=subtext)
            self.itemconfigure(t, fill=MUTED if kid == "FN" else FG)


# ============================================================================
class MainWindow:
    def __init__(self, ctl: AppController, start_hidden: bool = False):
        self.ctl = ctl
        self.root = tk.Tk()
        self.root.title("Trust GXT 833 Thado TKL – billentyűzet-kezelő")
        self.root.minsize(1000, 640)
        self.root.geometry("1250x740")
        setup_style(self.root)
        self.tray = None
        self._capture_cb: Callable[[str | None], None] | None = None
        self.edit_profile = tk.StringVar(value=DEFAULT_PROFILE)
        self.selected_key: str | None = None

        self._build()
        self.refresh_all()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.root.after(100, self._poll_events)
        if start_hidden:
            self.root.withdraw()

    # ----- adatelérés -----------------------------------------------------------
    @property
    def cfg(self) -> dict[str, Any]:
        return self.ctl.store.data

    def prof(self, name: str | None = None) -> dict[str, Any]:
        name = name or self.edit_profile.get()
        if name not in self.cfg["profiles"]:
            name = DEFAULT_PROFILE
            self.edit_profile.set(name)
        return self.cfg["profiles"][name]

    def commit(self) -> None:
        """Mentés JSON-ba és a motor frissítése."""
        try:
            self.ctl.save_and_apply()
        except OSError as e:
            messagebox.showerror("Mentés", f"Nem sikerült menteni a beállításokat:\n{e}", parent=self.root)
        self.refresh_all()

    # ----- felépítés ------------------------------------------------------------
    def _build(self) -> None:
        top = ttk.Frame(self.root, padding=(14, 10, 14, 4))
        top.pack(fill="x")
        ttk.Label(top, text="Trust GXT 833 Thado TKL", style="Title.TLabel").pack(side="left")
        self.status_lbl = tk.Label(top, text="", fg="white", font=("Segoe UI", 10, "bold"), padx=10, pady=3)
        self.status_lbl.pack(side="left", padx=14)
        self.toggle_btn = ttk.Button(top, text="", command=self.ctl.toggle_enabled)
        self.toggle_btn.pack(side="right")
        self.emergency_lbl = ttk.Label(top, text="", style="Muted.TLabel")
        self.emergency_lbl.pack(side="right", padx=10)

        info = ttk.Frame(self.root, padding=(14, 0, 14, 6))
        info.pack(fill="x")
        self.active_lbl = ttk.Label(info, text="")
        self.active_lbl.pack(side="left")
        self.fg_lbl = ttk.Label(info, text="", style="Muted.TLabel")
        self.fg_lbl.pack(side="left", padx=16)
        if not self.ctl.platform.supports_hook:
            ttk.Label(info, text="⚠ Nem Windows: csak a felület próbálható ki, a billentyűzet-funkciók nem élnek.",
                      foreground="#ffb347").pack(side="right")

        bar = ttk.Frame(self.root, padding=(14, 2, 14, 6))
        bar.pack(fill="x")
        ttk.Label(bar, text="Szerkesztett profil:").pack(side="left")
        self.profile_combo = ttk.Combobox(bar, textvariable=self.edit_profile, state="readonly", width=24)
        self.profile_combo.pack(side="left", padx=6)
        self.profile_combo.bind("<<ComboboxSelected>>", lambda _e: self.refresh_all())
        ttk.Label(bar, text="(a Billentyűzet, Makrók és Indítók fül ezt a profilt módosítja)",
                  style="Muted.TLabel").pack(side="left", padx=6)

        self.nb = ttk.Notebook(self.root)
        self.nb.pack(fill="both", expand=True, padx=14, pady=(0, 12))
        self._build_keyboard_tab()
        self._build_macros_tab()
        self._build_launchers_tab()
        self._build_profiles_tab()
        self._build_settings_tab()
        self._build_led_tab()

    # ----- 1. Billentyűzet ------------------------------------------------------
    def _build_keyboard_tab(self) -> None:
        tab = ttk.Frame(self.nb, style="Panel.TFrame", padding=12)
        self.nb.add(tab, text="Billentyűzet")
        self.kb = KeyboardCanvas(tab, self.select_key)
        self.kb.grid(row=0, column=0, rowspan=2, sticky="nw")

        side = ttk.Frame(tab, style="Panel.TFrame", padding=(16, 0, 0, 0))
        side.grid(row=0, column=1, sticky="new")
        tab.columnconfigure(1, weight=1)
        ttk.Label(side, text="Kiválasztott gomb", style="H.TLabel").pack(anchor="w")
        self.sel_lbl = ttk.Label(side, text="Kattints egy gombra a rajzon.", style="Panel.TLabel", wraplength=240)
        self.sel_lbl.pack(anchor="w", pady=(4, 10))
        ttk.Label(side, text="Átkiosztás erre:", style="Panel.TLabel").pack(anchor="w")
        self._target_labels = ["(eredeti – nincs átkiosztás)", label_of(NONE_TARGET)]
        self._target_ids: list[str | None] = [None, NONE_TARGET]
        seen = set(self._target_labels)
        for k in REMAP_TARGETS:
            lab = label_of(k.id)
            if lab in seen:
                lab = f"{lab} ({k.id})"
            seen.add(lab)
            self._target_labels.append(lab)
            self._target_ids.append(k.id)
        self.target_var = tk.StringVar()
        self.target_combo = ttk.Combobox(side, textvariable=self.target_var, values=self._target_labels,
                                         state="disabled", width=30, height=20)
        self.target_combo.pack(anchor="w", fill="x", pady=4)
        self.target_combo.bind("<<ComboboxSelected>>", lambda _e: self.apply_remap())
        self.sel_info = ttk.Label(side, text="", style="PanelMuted.TLabel", wraplength=240, justify="left")
        self.sel_info.pack(anchor="w", pady=(6, 14))

        ttk.Label(side, text="Tiltások ebben a profilban", style="H.TLabel").pack(anchor="w", pady=(8, 4))
        self.block_caps = tk.BooleanVar()
        self.block_win = tk.BooleanVar()
        ttk.Checkbutton(side, text="Caps Lock tiltása", variable=self.block_caps, style="Panel.TCheckbutton",
                        command=self._toggle_blocks).pack(anchor="w")
        ttk.Checkbutton(side, text="Windows gomb tiltása", variable=self.block_win, style="Panel.TCheckbutton",
                        command=self._toggle_blocks).pack(anchor="w")
        ttk.Label(side, text="(A Win+L és a Ctrl+Alt+Del biztonsági okból nem tiltható.)",
                  style="PanelMuted.TLabel", wraplength=240).pack(anchor="w", pady=(2, 10))

        legend = ttk.Frame(tab, style="Panel.TFrame")
        legend.grid(row=2, column=0, sticky="w", pady=(10, 0))
        for color, text in ((REMAPPED, "átkiosztva"), (DISABLED, "kikapcsolva"), (BLOCKED, "tiltva"),
                            (HOTKEY, "makró/indító gyorsbillentyű"), (KEY, "eredeti")):
            tk.Label(legend, bg=color, width=2).pack(side="left", padx=(0, 4))
            ttk.Label(legend, text=text, style="PanelMuted.TLabel").pack(side="left", padx=(0, 14))
        ttk.Label(tab, text="Az Fn gombot a billentyűzet maga kezeli, ezért nem osztható át.",
                  style="PanelMuted.TLabel").grid(row=3, column=0, sticky="w", pady=(4, 0))

    def select_key(self, kid: str) -> None:
        self.selected_key = kid
        self.kb.selected = kid
        self.refresh_keyboard()

    def apply_remap(self) -> None:
        kid = self.selected_key
        if not kid:
            return
        lab = self.target_var.get()
        if lab not in self._target_labels:
            return
        dst = self._target_ids[self._target_labels.index(lab)]
        remaps = self.prof()["remaps"]
        if dst is None or dst == kid:
            remaps.pop(kid, None)
        else:
            if kid in ("LCTRL", "LALT", "LSHIFT") and self._is_emergency_mod(kid):
                if not messagebox.askyesno(
                        "Figyelem", "Ez a gomb része a vészleállító gyorsbillentyűnek. A vészleállító ettől "
                        "még működik (a fizikai gombot figyeli), de biztosan átkiosztod?", parent=self.root):
                    self.refresh_keyboard()
                    return
            remaps[kid] = dst
        self.commit()

    def _is_emergency_mod(self, kid: str) -> bool:
        hk = try_parse(self.cfg.get("emergency_hotkey", ""))
        if not hk:
            return False
        return {"LCTRL": "ctrl", "LALT": "alt", "LSHIFT": "shift"}[kid] in hk.mods

    def _toggle_blocks(self) -> None:
        p = self.prof()
        p["block_capslock"] = self.block_caps.get()
        p["block_win"] = self.block_win.get()
        self.commit()

    def refresh_keyboard(self) -> None:
        p = self.prof()
        name = self.edit_profile.get()
        inherited = self.cfg["profiles"][DEFAULT_PROFILE] if (name != DEFAULT_PROFILE and p.get("inherit_default")) else None
        self.kb.refresh(p, inherited)
        self.block_caps.set(bool(p.get("block_capslock")))
        self.block_win.set(bool(p.get("block_win")))
        kid = self.selected_key
        if not kid:
            return
        k = KEY_BY_ID[kid]
        if k.vk is None:
            self.sel_lbl.configure(text="Fn – ezt a billentyűzet saját vezérlője kezeli.")
            self.target_combo.configure(state="disabled")
            self.target_var.set("")
            self.sel_info.configure(text="Az Fn-kombinációk listája a Világítás fülön található.")
            return
        self.sel_lbl.configure(text=f"{label_of(kid)}   (azonosító: {kid})")
        self.target_combo.configure(state="readonly")
        dst = p["remaps"].get(kid)
        info = []
        if dst is None and inherited and kid in inherited.get("remaps", {}):
            info.append(f"Az Alap profilból öröklve: → {label_of(inherited['remaps'][kid])}")
        idx = self._target_ids.index(dst) if dst in self._target_ids else 0
        self.target_var.set(self._target_labels[idx])
        for src_name, src in ((name, p),) + (((DEFAULT_PROFILE, inherited),) if inherited else ()):
            for item in src.get("macros", []) + src.get("launchers", []):
                hk = try_parse(item.get("hotkey", ""))
                if hk and hk.key == kid:
                    info.append(f"Gyorsbillentyű: {hk.pretty()} → {item.get('name', '?')}"
                                + (f"  [{src_name}]" if src_name != name else ""))
        self.sel_info.configure(text="\n".join(info))

    # ----- 2. Makrók --------------------------------------------------------------
    def _build_macros_tab(self) -> None:
        tab = ttk.Frame(self.nb, style="Panel.TFrame", padding=12)
        self.nb.add(tab, text="Makrók")
        cols = ("name", "hotkey", "steps", "repeat", "on")
        self.macro_tree = ttk.Treeview(tab, columns=cols, show="headings", selectmode="browse", height=14)
        for c, t, w in zip(cols, ("Név", "Gyorsbillentyű", "Lépések", "Ismétlés", "Aktív"), (220, 200, 80, 110, 60)):
            self.macro_tree.heading(c, text=t)
            self.macro_tree.column(c, width=w, anchor="w")
        self.macro_tree.pack(side="left", fill="both", expand=True)
        self.macro_tree.bind("<Double-1>", lambda _e: self.edit_macro())
        btns = ttk.Frame(tab, style="Panel.TFrame", padding=(12, 0, 0, 0))
        btns.pack(side="left", fill="y")
        for text, cmd in (("Új makró", lambda: self.edit_macro(new=True)), ("Szerkesztés", self.edit_macro),
                          ("Be / ki", self.toggle_macro), ("Másolás", self.copy_macro), ("Törlés", self.delete_macro)):
            ttk.Button(btns, text=text, command=cmd, width=16).pack(pady=3)
        ttk.Label(btns, text="Tipp: a makró gyorsbillentyűjét\nújra lenyomva a futó\nmakró leáll.",
                  style="PanelMuted.TLabel").pack(pady=12)

    def _sel_index(self, tree: ttk.Treeview) -> int | None:
        sel = tree.selection()
        return int(sel[0]) if sel else None

    def edit_macro(self, new: bool = False) -> None:
        macros = self.prof()["macros"]
        idx = None if new else self._sel_index(self.macro_tree)
        if not new and idx is None:
            return
        data = {"name": "Új makró", "hotkey": "", "repeat": 1, "enabled": True, "steps": []} if new \
            else copy.deepcopy(macros[idx])
        MacroEditor(self, data, lambda result: self._save_item("macros", idx, result),
                    orig=None if idx is None else macros[idx])

    def _save_item(self, lst: str, idx: int | None, item: dict) -> None:
        items = self.prof()[lst]
        if idx is None:
            items.append(item)
        else:
            items[idx] = item
        self.commit()

    def toggle_macro(self) -> None:
        idx = self._sel_index(self.macro_tree)
        if idx is not None:
            m = self.prof()["macros"][idx]
            m["enabled"] = not m.get("enabled", True)
            self.commit()

    def copy_macro(self) -> None:
        idx = self._sel_index(self.macro_tree)
        if idx is not None:
            m = copy.deepcopy(self.prof()["macros"][idx])
            m["name"] += " (másolat)"
            m["hotkey"] = ""
            self.prof()["macros"].append(m)
            self.commit()

    def delete_macro(self) -> None:
        idx = self._sel_index(self.macro_tree)
        if idx is not None and messagebox.askyesno("Törlés", "Biztosan törlöd a makrót?", parent=self.root):
            del self.prof()["macros"][idx]
            self.commit()

    def refresh_macros(self) -> None:
        self.macro_tree.delete(*self.macro_tree.get_children())
        for i, m in enumerate(self.prof()["macros"]):
            hk = try_parse(m.get("hotkey", ""))
            rep = int(m.get("repeat", 1) or 0)
            self.macro_tree.insert("", "end", iid=str(i), values=(
                m.get("name", ""), hk.pretty() if hk else "(nincs)", len(m.get("steps", [])),
                "amíg újra le nem nyomod" if rep == 0 else f"{rep}×", "igen" if m.get("enabled", True) else "nem"))

    # ----- 3. Indítók -------------------------------------------------------------
    def _build_launchers_tab(self) -> None:
        tab = ttk.Frame(self.nb, style="Panel.TFrame", padding=12)
        self.nb.add(tab, text="Indítók")
        cols = ("name", "hotkey", "type", "target", "on")
        self.launch_tree = ttk.Treeview(tab, columns=cols, show="headings", selectmode="browse", height=14)
        for c, t, w in zip(cols, ("Név", "Gyorsbillentyű", "Típus", "Cél", "Aktív"), (180, 180, 90, 320, 60)):
            self.launch_tree.heading(c, text=t)
            self.launch_tree.column(c, width=w, anchor="w")
        self.launch_tree.pack(side="left", fill="both", expand=True)
        self.launch_tree.bind("<Double-1>", lambda _e: self.edit_launcher())
        btns = ttk.Frame(tab, style="Panel.TFrame", padding=(12, 0, 0, 0))
        btns.pack(side="left", fill="y")
        for text, cmd in (("Új indító", lambda: self.edit_launcher(new=True)), ("Szerkesztés", self.edit_launcher),
                          ("Kipróbálás", self.test_launcher), ("Be / ki", self.toggle_launcher),
                          ("Törlés", self.delete_launcher)):
            ttk.Button(btns, text=text, command=cmd, width=16).pack(pady=3)

    def edit_launcher(self, new: bool = False) -> None:
        items = self.prof()["launchers"]
        idx = None if new else self._sel_index(self.launch_tree)
        if not new and idx is None:
            return
        data = {"name": "", "hotkey": "", "type": "program", "target": "", "args": "", "enabled": True} if new \
            else copy.deepcopy(items[idx])
        LauncherEditor(self, data, lambda result: self._save_item("launchers", idx, result),
                       orig=None if idx is None else items[idx])

    def test_launcher(self) -> None:
        idx = self._sel_index(self.launch_tree)
        if idx is not None:
            from .engine import Action
            self.ctl.runner.run(Action("launch", self.prof()["launchers"][idx]))

    def toggle_launcher(self) -> None:
        idx = self._sel_index(self.launch_tree)
        if idx is not None:
            it = self.prof()["launchers"][idx]
            it["enabled"] = not it.get("enabled", True)
            self.commit()

    def delete_launcher(self) -> None:
        idx = self._sel_index(self.launch_tree)
        if idx is not None and messagebox.askyesno("Törlés", "Biztosan törlöd az indítót?", parent=self.root):
            del self.prof()["launchers"][idx]
            self.commit()

    def refresh_launchers(self) -> None:
        names = {"program": "Program", "folder": "Mappa", "url": "Weboldal"}
        self.launch_tree.delete(*self.launch_tree.get_children())
        for i, it in enumerate(self.prof()["launchers"]):
            hk = try_parse(it.get("hotkey", ""))
            self.launch_tree.insert("", "end", iid=str(i), values=(
                it.get("name", ""), hk.pretty() if hk else "(nincs)", names.get(it.get("type"), "?"),
                it.get("target", ""), "igen" if it.get("enabled", True) else "nem"))

    # ----- 4. Profilok ------------------------------------------------------------
    def _build_profiles_tab(self) -> None:
        tab = ttk.Frame(self.nb, style="Panel.TFrame", padding=12)
        self.nb.add(tab, text="Profilok")
        left = ttk.Frame(tab, style="Panel.TFrame")
        left.pack(side="left", fill="y")
        ttk.Label(left, text="Profilok", style="H.TLabel").pack(anchor="w")
        self.prof_list = listbox_widget(left, width=26, height=14, exportselection=False)
        self.prof_list.pack(fill="both", expand=True, pady=4)
        self.prof_list.bind("<<ListboxSelect>>", self._on_prof_list)
        row = ttk.Frame(left, style="Panel.TFrame")
        row.pack(fill="x")
        for text, cmd in (("Új", self.new_profile), ("Átnevezés", self.rename_profile),
                          ("Másolás", self.copy_profile), ("Törlés", self.delete_profile)):
            ttk.Button(row, text=text, command=cmd).pack(side="left", padx=(0, 4))

        right = ttk.Frame(tab, style="Panel.TFrame", padding=(20, 0, 0, 0))
        right.pack(side="left", fill="both", expand=True)
        ttk.Label(right, text="Automatikus váltás", style="H.TLabel").pack(anchor="w")
        self.auto_var = tk.BooleanVar()
        ttk.Checkbutton(right, text="Profil automatikus váltása az aktív (előtérben lévő) program alapján",
                        variable=self.auto_var, style="Panel.TCheckbutton", command=self._set_auto).pack(anchor="w")
        mrow = ttk.Frame(right, style="Panel.TFrame")
        mrow.pack(anchor="w", pady=(4, 12))
        ttk.Label(mrow, text="Kézi profil (ha az automatikus váltás ki van kapcsolva):",
                  style="Panel.TLabel").pack(side="left")
        self.manual_var = tk.StringVar()
        self.manual_combo = ttk.Combobox(mrow, textvariable=self.manual_var, state="readonly", width=22)
        self.manual_combo.pack(side="left", padx=6)
        self.manual_combo.bind("<<ComboboxSelected>>", lambda _e: self.ctl.set_manual_profile(self.manual_var.get()))

        self.prof_title = ttk.Label(right, text="", style="H.TLabel")
        self.prof_title.pack(anchor="w", pady=(8, 2))
        self.inherit_var = tk.BooleanVar()
        self.inherit_chk = ttk.Checkbutton(right, text="Az Alap profil átkiosztásai, makrói és indítói is érvényesek",
                                           variable=self.inherit_var, style="Panel.TCheckbutton",
                                           command=self._set_inherit)
        self.inherit_chk.pack(anchor="w")
        ttk.Label(right, text="Programok, amelyeknél ez a profil bekapcsol (.exe nevek):",
                  style="Panel.TLabel").pack(anchor="w", pady=(10, 2))
        self.prog_list = listbox_widget(right, height=8)
        self.prog_list.pack(fill="x")
        prow = ttk.Frame(right, style="Panel.TFrame")
        prow.pack(anchor="w", pady=6)
        self.add_last_btn = ttk.Button(prow, text="Utoljára aktív program hozzáadása", command=self.add_last_program)
        self.add_last_btn.pack(side="left", padx=(0, 4))
        prow2 = ttk.Frame(right, style="Panel.TFrame")
        prow2.pack(anchor="w")
        ttk.Button(prow2, text="Futó programok közül…", command=self.add_running_program).pack(side="left", padx=(0, 4))
        ttk.Button(prow2, text="Kézzel…", command=self.add_program_manual).pack(side="left", padx=4)
        ttk.Button(prow2, text="Eltávolítás", command=self.remove_program).pack(side="left", padx=4)
        self.prof_hint = ttk.Label(right, text="", style="PanelMuted.TLabel", wraplength=560, justify="left")
        self.prof_hint.pack(anchor="w", pady=8)

    def _listed_profile(self) -> str | None:
        sel = self.prof_list.curselection()
        return self.prof_list.get(sel[0]) if sel else None

    def _on_prof_list(self, _e=None) -> None:
        name = self._listed_profile()
        if name:
            self.edit_profile.set(name)
            self.refresh_all()

    def _ask_name(self, title: str, initial: str = "") -> str | None:
        name = simpledialog.askstring(title, "Profil neve:", initialvalue=initial, parent=self.root)
        if name is None:
            return None
        name = name.strip()
        if not name:
            return None
        if name in self.cfg["profiles"]:
            messagebox.showerror(title, "Már van ilyen nevű profil.", parent=self.root)
            return None
        return name

    def new_profile(self) -> None:
        name = self._ask_name("Új profil")
        if name:
            self.cfg["profiles"][name] = new_profile()
            self.edit_profile.set(name)
            self.commit()

    def copy_profile(self) -> None:
        src = self.edit_profile.get()
        name = self._ask_name("Profil másolása", f"{src} másolat")
        if name:
            p = copy.deepcopy(self.cfg["profiles"][src])
            p["programs"] = []
            self.cfg["profiles"][name] = p
            self.edit_profile.set(name)
            self.commit()

    def rename_profile(self) -> None:
        old = self.edit_profile.get()
        if old == DEFAULT_PROFILE:
            messagebox.showinfo("Átnevezés", "Az Alap profil nem nevezhető át.", parent=self.root)
            return
        name = self._ask_name("Átnevezés", old)
        if name:
            profiles = self.cfg["profiles"]
            self.cfg["profiles"] = {(name if k == old else k): v for k, v in profiles.items()}
            if self.cfg["active_profile"] == old:
                self.cfg["active_profile"] = name
            self.edit_profile.set(name)
            self.commit()

    def delete_profile(self) -> None:
        name = self.edit_profile.get()
        if name == DEFAULT_PROFILE:
            messagebox.showinfo("Törlés", "Az Alap profil nem törölhető.", parent=self.root)
            return
        if messagebox.askyesno("Törlés", f"Biztosan törlöd a(z) „{name}” profilt?", parent=self.root):
            del self.cfg["profiles"][name]
            if self.cfg["active_profile"] == name:
                self.cfg["active_profile"] = DEFAULT_PROFILE
            self.edit_profile.set(DEFAULT_PROFILE)
            self.commit()

    def _set_auto(self) -> None:
        self.cfg["auto_switch"] = self.auto_var.get()
        self.commit()

    def _set_inherit(self) -> None:
        self.prof()["inherit_default"] = self.inherit_var.get()
        self.commit()

    def _add_program(self, exe: str) -> None:
        exe = os.path.basename(exe.strip().strip('"'))
        if not exe:
            return
        if not exe.lower().endswith(".exe"):
            exe += ".exe"
        name = self.edit_profile.get()
        if name == DEFAULT_PROFILE:
            messagebox.showinfo("Profil", "Az Alap profil mindig aktív, ha más nem illik.\n"
                                "Hozz létre egy új profilt a programhoz!", parent=self.root)
            return
        for other, p in self.cfg["profiles"].items():
            if other != name and exe.lower() in (x.lower() for x in p["programs"]):
                messagebox.showwarning("Profil", f"A(z) {exe} már a(z) „{other}” profilhoz tartozik.", parent=self.root)
                return
        progs = self.prof()["programs"]
        if exe.lower() not in (x.lower() for x in progs):
            progs.append(exe)
            self.commit()

    def add_last_program(self) -> None:
        if self.ctl.foreground:
            self._add_program(self.ctl.foreground)
        else:
            messagebox.showinfo("Program", "Még nincs észlelt program. Válts át a játékra/programra, "
                                "majd vissza ide.", parent=self.root)

    def add_program_manual(self) -> None:
        exe = simpledialog.askstring("Program", "A program .exe neve (pl. cs2.exe):", parent=self.root)
        if exe:
            self._add_program(exe)

    def add_running_program(self) -> None:
        names: list[str] = []
        if sys.platform == "win32":
            try:
                out = subprocess.run(["tasklist", "/fo", "csv", "/nh"], capture_output=True, text=True,
                                     creationflags=0x08000000).stdout  # CREATE_NO_WINDOW
                names = sorted({line.split('","')[0].strip('"') for line in out.splitlines() if line}, key=str.lower)
            except Exception as e:
                messagebox.showerror("Futó programok", str(e), parent=self.root)
                return
        if not names:
            messagebox.showinfo("Futó programok", "Nem sikerült lekérni a futó programokat.", parent=self.root)
            return
        PickDialog(self.root, "Futó programok", names, self._add_program)

    def remove_program(self) -> None:
        sel = self.prog_list.curselection()
        if sel:
            del self.prof()["programs"][sel[0]]
            self.commit()

    def refresh_profiles(self) -> None:
        names = list(self.cfg["profiles"].keys())
        self.profile_combo.configure(values=names)
        self.manual_combo.configure(values=names)
        self.manual_var.set(self.cfg.get("active_profile", DEFAULT_PROFILE))
        self.manual_combo.configure(state="disabled" if self.cfg.get("auto_switch") else "readonly")
        self.auto_var.set(bool(self.cfg.get("auto_switch")))
        cur = self.edit_profile.get()
        self.prof_list.delete(0, "end")
        for i, n in enumerate(names):
            self.prof_list.insert("end", n)
            if n == cur:
                self.prof_list.selection_set(i)
        p = self.prof()
        self.prof_title.configure(text=f"„{cur}” profil beállításai")
        self.inherit_var.set(bool(p.get("inherit_default", True)))
        self.inherit_chk.configure(state="disabled" if cur == DEFAULT_PROFILE else "normal")
        self.prog_list.delete(0, "end")
        for prog in p.get("programs", []):
            self.prog_list.insert("end", prog)
        last = self.ctl.foreground
        self.add_last_btn.configure(text=f"Utoljára aktív program hozzáadása: {last}" if last
                                    else "Utoljára aktív program hozzáadása")
        if cur == DEFAULT_PROFILE:
            hint = "Az Alap profil akkor él, ha egyik másik profil programja sincs előtérben."
        else:
            hint = ("Ha a játék rendszergazdaként fut, ezt az appot is rendszergazdaként kell indítani, "
                    "különben a Windows nem engedi elfogni a leütéseket abban az ablakban.")
        self.prof_hint.configure(text=hint)

    # ----- 5. Beállítások ---------------------------------------------------------
    def _build_settings_tab(self) -> None:
        tab = ttk.Frame(self.nb, style="Panel.TFrame", padding=16)
        self.nb.add(tab, text="Beállítások")
        ttk.Label(tab, text="Vészleállító gyorsbillentyű", style="H.TLabel").pack(anchor="w")
        ttk.Label(tab, text="Bármikor lenyomva azonnal kikapcsol minden átkiosztást, tiltást, makrót és indítót "
                            "(újra lenyomva visszakapcsol). Akkor is működik, ha az ablak rejtve van.",
                  style="PanelMuted.TLabel", wraplength=700).pack(anchor="w", pady=(2, 6))
        row = ttk.Frame(tab, style="Panel.TFrame")
        row.pack(anchor="w")
        self.emerg_field = HotkeyField(row, self, self.cfg.get("emergency_hotkey", ""), style="Panel.TFrame")
        self.emerg_field.pack(side="left")
        ttk.Button(row, text="Mentés", style="Accent.TButton", command=self._save_emergency).pack(side="left", padx=8)

        ttk.Label(tab, text="Ablak és indítás", style="H.TLabel").pack(anchor="w", pady=(20, 4))
        self.tray_var = tk.BooleanVar()
        self.startmin_var = tk.BooleanVar()
        self.autostart_var = tk.BooleanVar()
        ttk.Checkbutton(tab, text="Az ablak bezárásakor a tálcán fusson tovább", variable=self.tray_var,
                        style="Panel.TCheckbutton", command=self._save_window_opts).pack(anchor="w")
        ttk.Checkbutton(tab, text="Indításkor csak a tálcaikon jelenjen meg", variable=self.startmin_var,
                        style="Panel.TCheckbutton", command=self._save_window_opts).pack(anchor="w")
        ttk.Checkbutton(tab, text="Induljon el a Windows-zal (bejelentkezéskor)", variable=self.autostart_var,
                        style="Panel.TCheckbutton", command=self._set_autostart).pack(anchor="w")

        ttk.Label(tab, text="Beállításfájl", style="H.TLabel").pack(anchor="w", pady=(20, 4))
        ttk.Label(tab, text=str(self.ctl.store.path), style="PanelMuted.TLabel").pack(anchor="w")
        frow = ttk.Frame(tab, style="Panel.TFrame")
        frow.pack(anchor="w", pady=6)
        ttk.Button(frow, text="Mappa megnyitása", command=self._open_config_dir).pack(side="left")
        ttk.Button(frow, text="Exportálás…", command=self._export).pack(side="left", padx=6)
        ttk.Button(frow, text="Importálás…", command=self._import).pack(side="left")

        admin = self.ctl.platform.is_admin()
        ttk.Label(tab, text=("Az app rendszergazdaként fut." if admin else
                             "Az app normál jogokkal fut. Rendszergazdaként futó játékokban csak akkor működik, "
                             "ha az appot is rendszergazdaként indítod."),
                  style="PanelMuted.TLabel", wraplength=700).pack(anchor="w", pady=(20, 0))

    def _save_emergency(self) -> None:
        text = self.emerg_field.get()
        try:
            hk = parse_hotkey(text)
        except HotkeyError as e:
            messagebox.showerror("Vészleállító", str(e), parent=self.root)
            return
        if not hk.mods:
            messagebox.showerror("Vészleállító", "Használj legalább egy módosítót (pl. ctrl+alt+shift+F12), "
                                 "különben véletlenül is megnyomhatod.", parent=self.root)
            return
        self.cfg["emergency_hotkey"] = hk.to_string()
        self.commit()
        messagebox.showinfo("Vészleállító", f"Elmentve: {hk.pretty()}", parent=self.root)

    def _save_window_opts(self) -> None:
        self.cfg["minimize_to_tray"] = self.tray_var.get()
        self.cfg["start_minimized"] = self.startmin_var.get()
        self.commit()

    def _set_autostart(self) -> None:
        try:
            self.ctl.platform.set_autostart(self.autostart_var.get())
        except OSError as e:
            messagebox.showerror("Automatikus indítás", str(e), parent=self.root)
        self.autostart_var.set(self.ctl.platform.get_autostart())

    def _open_config_dir(self) -> None:
        try:
            self.ctl.platform.open_target("folder", str(self.ctl.store.path.parent))
        except Exception as e:
            messagebox.showerror("Mappa", str(e), parent=self.root)

    def _export(self) -> None:
        import json
        path = filedialog.asksaveasfilename(parent=self.root, defaultextension=".json",
                                            filetypes=[("JSON", "*.json")], initialfile="trust_gxt833_beallitasok.json")
        if path:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(self.cfg, f, ensure_ascii=False, indent=2)

    def _import(self) -> None:
        import json
        from .config import normalize
        path = filedialog.askopenfilename(parent=self.root, filetypes=[("JSON", "*.json")])
        if not path:
            return
        try:
            with open(path, encoding="utf-8") as f:
                data = normalize(json.load(f))
        except (OSError, ValueError) as e:
            messagebox.showerror("Importálás", f"Hibás fájl: {e}", parent=self.root)
            return
        if messagebox.askyesno("Importálás", "A jelenlegi beállítások felülíródnak. Folytatod?", parent=self.root):
            with self.ctl.store.lock:
                self.ctl.store.data = data
            self.edit_profile.set(DEFAULT_PROFILE)
            self.commit()

    def refresh_settings(self) -> None:
        self.tray_var.set(bool(self.cfg.get("minimize_to_tray")))
        self.startmin_var.set(bool(self.cfg.get("start_minimized")))
        self.autostart_var.set(self.ctl.platform.get_autostart())

    # ----- 6. Világítás -------------------------------------------------------------
    def _build_led_tab(self) -> None:
        tab = ttk.Frame(self.nb, style="Panel.TFrame", padding=12)
        self.nb.add(tab, text="Világítás (súgó)")
        box = ttk.Frame(tab, style="Panel.TFrame")
        box.pack(fill="both", expand=True)
        help_box = text_widget(box, height=18)
        sb = ttk.Scrollbar(box, orient="vertical", command=help_box.yview)
        help_box.configure(yscrollcommand=sb.set)
        help_box.insert("1.0", LED_HELP)
        help_box.configure(state="disabled")
        sb.pack(side="right", fill="y")
        help_box.pack(side="left", fill="both", expand=True)
        ttk.Label(tab, text="Saját jegyzeteim a világításról:", style="Panel.TLabel").pack(anchor="w", pady=(10, 2))
        self.led_notes = text_widget(tab, height=5)
        self.led_notes.insert("1.0", self.cfg.get("led_notes", ""))
        self.led_notes.pack(fill="x")
        ttk.Button(tab, text="Jegyzet mentése", command=self._save_notes).pack(anchor="e", pady=6)

    def _save_notes(self) -> None:
        self.cfg["led_notes"] = self.led_notes.get("1.0", "end-1c")
        self.commit()

    # ----- állapot ------------------------------------------------------------------
    def refresh_status(self) -> None:
        en = self.ctl.engine.enabled
        self.status_lbl.configure(text="● AKTÍV" if en else "● VÉSZLEÁLLÍTVA",
                                  bg=OK_GREEN if en else DISABLED)
        self.toggle_btn.configure(text="Vészleállítás (mindent kikapcsol)" if en else "Visszakapcsolás",
                                  style="Danger.TButton" if en else "Go.TButton")
        hk = try_parse(self.cfg.get("emergency_hotkey", ""))
        self.emergency_lbl.configure(text=f"Vészleállító: {hk.pretty()}" if hk else "Vészleállító: NINCS BEÁLLÍTVA")
        mode = "automatikus" if self.cfg.get("auto_switch") else "kézi"
        self.active_lbl.configure(text=f"Aktív profil: {self.ctl.current_profile}  ({mode} váltás)")
        self.fg_lbl.configure(text=f"Előtérben: {self.ctl.foreground or '–'}")
        if self.tray:
            self.tray.update(en, self.ctl.current_profile)

    def refresh_all(self) -> None:
        self.refresh_profiles()
        self.refresh_keyboard()
        self.refresh_macros()
        self.refresh_launchers()
        self.refresh_settings()
        self.refresh_status()

    # ----- események a háttérszálakból ----------------------------------------------
    def capture_hotkey(self, cb: Callable[[str | None], None]) -> None:
        self._capture_cb = cb
        self.ctl.engine.start_capture(lambda combo: self.ctl.events.put(("capture", combo)))

    def _poll_events(self) -> None:
        try:
            while True:
                kind, val = self.ctl.events.get_nowait()
                if kind == "capture" and self._capture_cb:
                    cb, self._capture_cb = self._capture_cb, None
                    cb(val)
                elif kind == "error":
                    messagebox.showwarning("Trust GXT 833", val, parent=self.root)
                elif kind == "enabled":
                    with self.ctl.store.lock:
                        self.cfg["enabled"] = val
                    self.refresh_status()
                elif kind in ("profile", "foreground"):
                    self.refresh_status()
                    if kind == "foreground":
                        self.refresh_profiles()
        except Exception:  # queue.Empty vagy UI-hiba – a ciklus fusson tovább
            pass
        self.root.after(100, self._poll_events)

    # ----- ablak / tálca --------------------------------------------------------------
    def show(self) -> None:
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def on_close(self) -> None:
        if self.tray and self.tray.icon and self.cfg.get("minimize_to_tray", True):
            self.root.withdraw()
        else:
            self.quit()

    def quit(self) -> None:
        self.ctl.engine.cancel_capture()
        if self.tray:
            self.tray.stop()
        self.ctl.stop()
        self.root.quit()

    def run(self) -> None:
        self.root.mainloop()


# ============================================================================
class PickDialog(tk.Toplevel):
    def __init__(self, parent, title: str, items: list[str], on_pick: Callable[[str], None]):
        super().__init__(parent, bg=PANEL)
        self.title(title)
        self.transient(parent)
        self.geometry("360x460")
        self.items, self.on_pick = items, on_pick
        self.filter = tk.StringVar()
        e = ttk.Entry(self, textvariable=self.filter)
        e.pack(fill="x", padx=10, pady=(10, 4))
        e.focus_set()
        self.lb = listbox_widget(self)
        self.lb.pack(fill="both", expand=True, padx=10)
        self.lb.bind("<Double-1>", lambda _e: self._ok())
        ttk.Button(self, text="Hozzáadás", style="Accent.TButton", command=self._ok).pack(pady=8)
        self.filter.trace_add("write", lambda *_: self._fill())
        self._fill()

    def _fill(self) -> None:
        f = self.filter.get().lower()
        self.lb.delete(0, "end")
        for it in self.items:
            if f in it.lower():
                self.lb.insert("end", it)

    def _ok(self) -> None:
        sel = self.lb.curselection()
        if sel:
            self.on_pick(self.lb.get(sel[0]))
            self.destroy()


class _Editor(tk.Toplevel):
    def __init__(self, gui: MainWindow, title: str):
        super().__init__(gui.root, bg=PANEL)
        self.gui = gui
        self.title(title)
        self.transient(gui.root)
        self.body = ttk.Frame(self, style="Panel.TFrame", padding=14)
        self.body.pack(fill="both", expand=True)

    def _row(self, label: str, widget_factory, r: int):
        ttk.Label(self.body, text=label, style="Panel.TLabel").grid(row=r, column=0, sticky="nw", pady=4, padx=(0, 10))
        w = widget_factory(self.body)
        w.grid(row=r, column=1, sticky="we", pady=4)
        return w

    def _check_hotkey(self, text: str, own: dict | None) -> bool:
        if not text:
            return True
        try:
            hk = parse_hotkey(text)
        except HotkeyError as e:
            messagebox.showerror("Gyorsbillentyű", str(e), parent=self)
            return False
        em = try_parse(self.gui.cfg.get("emergency_hotkey", ""))
        if em and em == hk:
            messagebox.showerror("Gyorsbillentyű", "Ez a vészleállító gyorsbillentyű, válassz mást.", parent=self)
            return False
        if not hk.mods and not re.fullmatch(r"F\d+", hk.key) and hk.key not in ("PAUSE", "SCRLK", "PRTSC", "INSERT"):
            if not messagebox.askyesno("Gyorsbillentyű", f"A(z) {hk.pretty()} módosító nélkül el fogja nyelni "
                                       "ezt a gombot gépelés közben is. Biztosan így akarod?", parent=self):
                return False
        p = self.gui.prof()
        for item in p["macros"] + p["launchers"]:
            if item is own:
                continue
            other = try_parse(item.get("hotkey", ""))
            if other == hk and item.get("enabled", True):
                if not messagebox.askyesno("Ütközés", f"A(z) {hk.pretty()} már foglalt: „{item.get('name')}”. "
                                           "Mégis mented?", parent=self):
                    return False
        return True


class MacroEditor(_Editor):
    def __init__(self, gui: MainWindow, data: dict, on_save: Callable[[dict], None], orig: dict | None = None):
        super().__init__(gui, "Makró szerkesztése")
        self.data, self.on_save = data, on_save
        self.orig = orig
        self._rec_timer = None
        self.steps: list[dict] = list(data.get("steps", []))
        self.geometry("780x640")
        b = self.body
        b.columnconfigure(1, weight=1)
        self.name_var = tk.StringVar(value=data.get("name", ""))
        self._row("Név:", lambda p: ttk.Entry(p, textvariable=self.name_var), 0)
        self.hk = self._row("Gyorsbillentyű:", lambda p: HotkeyField(p, gui, data.get("hotkey", ""), "Panel.TFrame"), 1)
        self.repeat_var = tk.StringVar(value=str(data.get("repeat", 1)))
        rep = self._row("Ismétlés:", lambda p: ttk.Frame(p, style="Panel.TFrame"), 2)
        ttk.Spinbox(rep, from_=0, to=1000, textvariable=self.repeat_var, width=6).pack(side="left")
        ttk.Label(rep, text="(0 = ismétlés, amíg újra le nem nyomod a gyorsbillentyűt)",
                  style="PanelMuted.TLabel").pack(side="left", padx=8)

        ttk.Label(b, text="Lépések:", style="Panel.TLabel").grid(row=3, column=0, sticky="nw", pady=4)
        mid = ttk.Frame(b, style="Panel.TFrame")
        mid.grid(row=3, column=1, sticky="nsew")
        b.rowconfigure(3, weight=1)
        self.lb = listbox_widget(mid, height=14)
        self.lb.pack(side="left", fill="both", expand=True)
        self.lb.bind("<Double-1>", lambda _e: self.edit_step())
        side = ttk.Frame(mid, style="Panel.TFrame", padding=(8, 0, 0, 0))
        side.pack(side="left", fill="y")
        for t in ("tap", "down", "up"):
            ttk.Button(side, text=f"+ {STEP_TYPES[t]}", width=18, command=lambda t=t: self.add_key_step(t)).pack(pady=1)
        ttk.Button(side, text="+ Várakozás", width=18, command=self.add_delay).pack(pady=1)
        ttk.Button(side, text="+ Szöveg", width=18, command=self.add_text).pack(pady=1)
        ttk.Button(side, text="Szerkesztés", width=18, command=self.edit_step).pack(pady=(10, 1))
        ttk.Button(side, text="▲ Fel", width=18, command=lambda: self.move(-1)).pack(pady=1)
        ttk.Button(side, text="▼ Le", width=18, command=lambda: self.move(1)).pack(pady=1)
        ttk.Button(side, text="Törlés", width=18, command=self.delete_step).pack(pady=1)
        ttk.Button(side, text="Összes törlése", width=18, command=self.clear).pack(pady=1)

        rec = ttk.Frame(b, style="Panel.TFrame")
        rec.grid(row=4, column=1, sticky="w", pady=8)
        self.rec_btn = ttk.Button(rec, text="⏺ Felvétel indítása", command=self.toggle_record, style="Danger.TButton")
        self.rec_btn.pack(side="left")
        self.delay_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(rec, text="Késleltetések rögzítése", variable=self.delay_var,
                        style="Panel.TCheckbutton").pack(side="left", padx=10)
        self.rec_lbl = ttk.Label(b, text="", style="PanelMuted.TLabel", wraplength=600)
        self.rec_lbl.grid(row=5, column=1, sticky="w")

        btns = ttk.Frame(b, style="Panel.TFrame")
        btns.grid(row=6, column=1, sticky="e", pady=(10, 0))
        ttk.Button(btns, text="Mégse", command=self.cancel).pack(side="right")
        ttk.Button(btns, text="Mentés", style="Accent.TButton", command=self.save).pack(side="right", padx=6)
        self.protocol("WM_DELETE_WINDOW", self.cancel)
        self._fill()

    def _fill(self, select: int | None = None) -> None:
        self.lb.delete(0, "end")
        for i, s in enumerate(self.steps, 1):
            self.lb.insert("end", f"{i:>3}.  {describe_step(s)}")
        if select is not None and 0 <= select < len(self.steps):
            self.lb.selection_set(select)
            self.lb.see(select)

    def _insert_pos(self) -> int:
        sel = self.lb.curselection()
        return sel[0] + 1 if sel else len(self.steps)

    def _pick_key(self, title: str, initial: str | None = None) -> str | None:
        labels = [label_of(k.id) + ("" if label_of(k.id) == k.id else f"  [{k.id}]") for k in REMAP_TARGETS]
        ids = [k.id for k in REMAP_TARGETS]
        result: list[str | None] = [None]
        dlg = tk.Toplevel(self, bg=PANEL)
        dlg.title(title)
        dlg.transient(self)
        var = tk.StringVar(value=labels[ids.index(initial)] if initial in ids else labels[0])
        cb = ttk.Combobox(dlg, textvariable=var, values=labels, state="readonly", width=32, height=20)
        cb.pack(padx=14, pady=14)

        def ok():
            result[0] = ids[labels.index(var.get())]
            dlg.destroy()
        ttk.Button(dlg, text="OK", style="Accent.TButton", command=ok).pack(pady=(0, 12))
        dlg.grab_set()
        self.wait_window(dlg)
        return result[0]

    def add_key_step(self, kind: str) -> None:
        kid = self._pick_key(STEP_TYPES[kind])
        if kid:
            pos = self._insert_pos()
            self.steps.insert(pos, {"type": kind, "key": kid})
            self._fill(pos)

    def add_delay(self) -> None:
        ms = simpledialog.askinteger("Várakozás", "Várakozás ezredmásodpercben:", initialvalue=100,
                                     minvalue=0, maxvalue=600000, parent=self)
        if ms is not None:
            pos = self._insert_pos()
            self.steps.insert(pos, {"type": "delay", "ms": ms})
            self._fill(pos)

    def add_text(self) -> None:
        txt = simpledialog.askstring("Szöveg", "Beírandó szöveg (ékezetek is működnek):", parent=self)
        if txt:
            pos = self._insert_pos()
            self.steps.insert(pos, {"type": "text", "text": txt})
            self._fill(pos)

    def edit_step(self) -> None:
        sel = self.lb.curselection()
        if not sel:
            return
        i = sel[0]
        s = self.steps[i]
        if s["type"] == "delay":
            ms = simpledialog.askinteger("Várakozás", "Ezredmásodperc:", initialvalue=s.get("ms", 0),
                                         minvalue=0, maxvalue=600000, parent=self)
            if ms is not None:
                s["ms"] = ms
        elif s["type"] == "text":
            txt = simpledialog.askstring("Szöveg", "Szöveg:", initialvalue=s.get("text", ""), parent=self)
            if txt is not None:
                s["text"] = txt
        else:
            kid = self._pick_key("Gomb", s.get("key"))
            if kid:
                s["key"] = kid
        self._fill(i)

    def move(self, d: int) -> None:
        sel = self.lb.curselection()
        if not sel:
            return
        i, j = sel[0], sel[0] + d
        if 0 <= j < len(self.steps):
            self.steps[i], self.steps[j] = self.steps[j], self.steps[i]
            self._fill(j)

    def delete_step(self) -> None:
        sel = self.lb.curselection()
        if sel:
            del self.steps[sel[0]]
            self._fill(min(sel[0], len(self.steps) - 1))

    def clear(self) -> None:
        if self.steps and messagebox.askyesno("Törlés", "Minden lépést törölsz?", parent=self):
            self.steps.clear()
            self._fill()

    def toggle_record(self) -> None:
        eng = self.gui.ctl.engine
        if eng.recording:
            if self._rec_timer:
                self.after_cancel(self._rec_timer)
                self._rec_timer = None
            new = eng.stop_recording(with_delays=self.delay_var.get())
            self.steps.extend(new)
            self._fill(len(self.steps) - 1)
            self.rec_btn.configure(text="⏺ Felvétel indítása")
            self.rec_lbl.configure(text=f"{len(new)} lépés hozzáadva.")
            return
        if not self.gui.ctl.platform.supports_hook:
            messagebox.showinfo("Felvétel", "A felvétel csak Windowson működik.", parent=self)
            return
        eng.start_recording()
        self.rec_btn.configure(text="■ Felvétel leállítása")
        self.rec_lbl.configure(text="Felvétel… Minden leütést rögzítek (a programok közben nem kapják meg). "
                                    "A leállításhoz kattints az egérrel a gombra. "
                                    "A vészleállító gyorsbillentyű elveti a felvételt. 2 perc után magától leáll.")
        self._rec_timer = self.after(120_000, self._auto_stop)
        self._watch_record()

    def _auto_stop(self) -> None:
        self._rec_timer = None
        if self.winfo_exists() and self.gui.ctl.engine.recording:
            self.toggle_record()

    def _watch_record(self) -> None:
        if not self.winfo_exists():
            return
        if self.rec_btn.cget("text").startswith("■") and not self.gui.ctl.engine.recording:
            self.rec_btn.configure(text="⏺ Felvétel indítása")
            self.rec_lbl.configure(text="A felvételt a vészleállító megszakította.")
            return
        if self.gui.ctl.engine.recording:
            self.after(200, self._watch_record)

    def cancel(self) -> None:
        if self.gui.ctl.engine.recording:
            self.gui.ctl.engine.stop_recording()
        self.destroy()

    def save(self) -> None:
        if self.gui.ctl.engine.recording:
            self.toggle_record()
        name = self.name_var.get().strip() or "Névtelen makró"
        hk = self.hk.get()
        if not self._check_hotkey(hk, self.orig):
            return
        try:
            repeat = max(0, min(int(self.repeat_var.get()), 1000))
        except ValueError:
            repeat = 1
        h = try_parse(hk)
        self.on_save({"name": name, "hotkey": h.to_string() if h else "", "repeat": repeat,
                      "enabled": self.data.get("enabled", True), "steps": self.steps})
        self.destroy()


class LauncherEditor(_Editor):
    def __init__(self, gui: MainWindow, data: dict, on_save: Callable[[dict], None], orig: dict | None = None):
        super().__init__(gui, "Indító szerkesztése")
        self.data, self.on_save = data, on_save
        self.orig = orig
        b = self.body
        b.columnconfigure(1, weight=1)
        self.geometry("680x300")
        self.name_var = tk.StringVar(value=data.get("name", ""))
        self._row("Név:", lambda p: ttk.Entry(p, textvariable=self.name_var), 0)
        self.hk = self._row("Gyorsbillentyű:", lambda p: HotkeyField(p, gui, data.get("hotkey", ""), "Panel.TFrame"), 1)
        self.type_var = tk.StringVar(value=data.get("type", "program"))
        tr = self._row("Típus:", lambda p: ttk.Frame(p, style="Panel.TFrame"), 2)
        for val, text in (("program", "Program"), ("folder", "Mappa"), ("url", "Weboldal")):
            ttk.Radiobutton(tr, text=text, value=val, variable=self.type_var).pack(side="left", padx=(0, 12))
        self.target_var = tk.StringVar(value=data.get("target", ""))
        trow = self._row("Cél:", lambda p: ttk.Frame(p, style="Panel.TFrame"), 3)
        ttk.Entry(trow, textvariable=self.target_var).pack(side="left", fill="x", expand=True)
        ttk.Button(trow, text="Tallózás…", command=self.browse).pack(side="left", padx=(6, 0))
        self.args_var = tk.StringVar(value=data.get("args", ""))
        self._row("Paraméterek:", lambda p: ttk.Entry(p, textvariable=self.args_var), 4)
        ttk.Label(b, text="Program: .exe vagy parancsikon (.lnk).  Weboldal: pl. https://www.youtube.com\n"
                          "Paraméterek csak programnál (nem kötelező).",
                  style="PanelMuted.TLabel").grid(row=5, column=1, sticky="w")
        btns = ttk.Frame(b, style="Panel.TFrame")
        btns.grid(row=6, column=1, sticky="e", pady=(14, 0))
        ttk.Button(btns, text="Mégse", command=self.destroy).pack(side="right")
        ttk.Button(btns, text="Mentés", style="Accent.TButton", command=self.save).pack(side="right", padx=6)

    def browse(self) -> None:
        t = self.type_var.get()
        if t == "folder":
            path = filedialog.askdirectory(parent=self)
        elif t == "program":
            path = filedialog.askopenfilename(parent=self, filetypes=[("Programok", "*.exe *.lnk *.bat *.cmd"),
                                                                      ("Minden fájl", "*.*")])
        else:
            return
        if path:
            self.target_var.set(os.path.normpath(path))
            if not self.name_var.get():
                self.name_var.set(os.path.splitext(os.path.basename(path))[0] or path)

    def save(self) -> None:
        target = self.target_var.get().strip()
        if not target:
            messagebox.showerror("Indító", "Add meg a célt!", parent=self)
            return
        t = self.type_var.get()
        if t in ("program", "folder") and not os.path.exists(os.path.expandvars(target.strip('"'))):
            if not messagebox.askyesno("Indító", "Ez az útvonal most nem létezik. Mégis mented?", parent=self):
                return
        hk = self.hk.get()
        if not self._check_hotkey(hk, self.orig):
            return
        h = try_parse(hk)
        self.on_save({"name": self.name_var.get().strip() or os.path.basename(target) or target,
                      "hotkey": h.to_string() if h else "", "type": t, "target": target,
                      "args": self.args_var.get().strip() if t == "program" else "",
                      "enabled": self.data.get("enabled", True)})
        self.destroy()
