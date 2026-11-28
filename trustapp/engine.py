"""A billentyűzet-motor: minden leütésről eldönti, hogy továbbengedi, letiltja vagy
átalakítja-e. Platformfüggetlen, így Windows nélkül is tesztelhető.

A Windows-hook minden fizikai leütésnél meghívja a `handle(vk, down)` metódust.
Ha True-t ad vissza, a leütést elnyeljük (a többi program nem kapja meg).
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Protocol

from .config import DEFAULT_PROFILE
from .hotkeys import try_parse
from .keys import KEY_BY_ID, KEY_BY_VK, MODIFIER_VKS, NONE_TARGET, Key

VK_CAPITAL = 0x14
VK_LWIN, VK_RWIN = 0x5B, 0x5C
VK_MASK = 0xE8  # kiosztatlan VK: elnyomja a Start menüt / Alt-menüt gyorsbillentyű után


class Output(Protocol):
    def send_key(self, key: Key, down: bool) -> None: ...
    def send_vk(self, vk: int, down: bool) -> None: ...
    def send_text(self, text: str) -> None: ...


@dataclass
class Action:
    kind: str                 # "macro" vagy "launch"
    data: dict[str, Any]
    hotkey: str = ""


@dataclass
class CompiledProfile:
    name: str
    remaps: dict[int, Key | None] = field(default_factory=dict)   # None = kikapcsolt gomb
    hotkeys: dict[tuple[frozenset, int], Action] = field(default_factory=dict)
    block_capslock: bool = False
    block_win: bool = False
    warnings: list[str] = field(default_factory=list)


def compile_profile(cfg: dict[str, Any], name: str) -> CompiledProfile:
    profiles = cfg["profiles"]
    prof = profiles.get(name) or profiles[DEFAULT_PROFILE]
    layers = [prof]
    if name != DEFAULT_PROFILE and prof.get("inherit_default", True):
        layers = [profiles[DEFAULT_PROFILE], prof]

    cp = CompiledProfile(name=name,
                         block_capslock=bool(prof.get("block_capslock")),
                         block_win=bool(prof.get("block_win")))
    for layer in layers:  # a későbbi réteg felülírja a korábbit
        seen: set[tuple[frozenset, int]] = set()
        for src, dst in layer.get("remaps", {}).items():
            sk = KEY_BY_ID.get(src)
            if sk is None or sk.vk is None:
                continue
            if dst == NONE_TARGET:
                cp.remaps[sk.vk] = None
            elif dst in KEY_BY_ID and KEY_BY_ID[dst].vk is not None:
                cp.remaps[sk.vk] = KEY_BY_ID[dst]
        for kind, lst in (("macro", "macros"), ("launch", "launchers")):
            for item in layer.get(lst, []):
                if not item.get("enabled", True):
                    continue
                hk = try_parse(item.get("hotkey", ""))
                if hk is None:
                    continue
                vk = KEY_BY_ID[hk.key].vk
                k = (hk.mods, vk)
                if k in seen:
                    cp.warnings.append(f"Ütköző gyorsbillentyű: {hk.pretty()}")
                seen.add(k)
                cp.hotkeys[k] = Action(kind, item, hk.to_string())
    return cp


class Engine:
    def __init__(self, output: Output, run_action: Callable[[Action], None] | None = None,
                 cancel_actions: Callable[[], None] | None = None):
        self.output = output
        self.run_action = run_action or (lambda a: None)
        self.cancel_actions = cancel_actions or (lambda: None)
        self.lock = threading.RLock()
        self.enabled = True
        self.profile = CompiledProfile(DEFAULT_PROFILE)
        self.emergency: tuple[frozenset, int] | None = None
        self.down_vks: set[int] = set()        # fizikailag lenyomva
        self.suppressed: set[int] = set()      # lenyomásukat elnyeltük, a felengedést is el kell
        self.active_remaps: dict[int, Key | None] = {}
        self._capture_cb: Callable[[str], None] | None = None
        self._recording: list[tuple[str, str, float]] | None = None
        self.on_enabled_changed: Callable[[bool], None] | None = None

    # ----- beállítás -------------------------------------------------------
    def set_emergency_hotkey(self, text: str) -> bool:
        hk = try_parse(text)
        with self.lock:
            self.emergency = (hk.mods, KEY_BY_ID[hk.key].vk) if hk else None
        return hk is not None

    def set_profile(self, profile: CompiledProfile) -> None:
        with self.lock:
            self.profile = profile

    def set_enabled(self, value: bool, notify: bool = True) -> None:
        with self.lock:
            if self.enabled == value:
                return
            self.enabled = value
            if not value:
                self._release_all()
        if not value:
            self.cancel_actions()
        if notify and self.on_enabled_changed:
            self.on_enabled_changed(value)

    def _release_all(self) -> None:
        for _vk, target in list(self.active_remaps.items()):
            if target is not None:
                self.output.send_key(target, False)
        self.active_remaps.clear()

    # ----- felvétel / rögzítés ---------------------------------------------
    def start_capture(self, cb: Callable[[str], None]) -> None:
        """A következő billentyűkombinációt a cb kapja meg szövegként (pl. 'ctrl+K')."""
        with self.lock:
            self._capture_cb = cb

    def cancel_capture(self) -> None:
        with self.lock:
            self._capture_cb = None

    def start_recording(self) -> None:
        with self.lock:
            self._recording = []

    @property
    def recording(self) -> bool:
        return self._recording is not None

    def stop_recording(self, with_delays: bool = True, max_delay_ms: int = 2000) -> list[dict]:
        with self.lock:
            events, self._recording = self._recording or [], None
        steps: list[dict] = []
        last_t: float | None = None
        held: set[str] = set()
        for kind, kid, t in events:
            if kind == "down" and kid in held:
                continue  # automatikus ismétlés kihagyása
            if with_delays and last_t is not None:
                ms = int(min((t - last_t) * 1000, max_delay_ms))
                if ms >= 5:
                    steps.append({"type": "delay", "ms": ms})
            last_t = t
            (held.add if kind == "down" else held.discard)(kid)
            steps.append({"type": kind, "key": kid})
        for kid in held:  # amit nem engedtek fel a felvétel végéig
            steps.append({"type": "up", "key": kid})
        return steps

    # ----- állapot ----------------------------------------------------------
    def physical_mods(self) -> set[str]:
        with self.lock:
            return {MODIFIER_VKS[v] for v in self.down_vks if v in MODIFIER_VKS}

    def held_modifier_vks(self) -> list[int]:
        with self.lock:
            return [v for v in self.down_vks if v in MODIFIER_VKS]

    # ----- a lényeg -----------------------------------------------------------
    def handle(self, vk: int, down: bool) -> bool:
        with self.lock:
            is_mod = vk in MODIFIER_VKS
            if down:
                mods = frozenset(MODIFIER_VKS[v] for v in self.down_vks if v in MODIFIER_VKS and v != vk)
                self.down_vks.add(vk)
            else:
                self.down_vks.discard(vk)
                mods = frozenset()

            # 1) Elnyelt gomb felengedése / ismétlődő lenyomása
            if vk in self.suppressed:
                if not down:
                    self.suppressed.discard(vk)
                return True

            # 2) Gyorsbillentyű-felvétel a felületről
            if self._capture_cb is not None and down and not is_mod:
                key = KEY_BY_VK.get(vk)
                if key is not None:
                    cb, self._capture_cb = self._capture_cb, None
                    combo = "+".join([m for m in ("ctrl", "alt", "shift", "win") if m in mods] + [key.id])
                    self.suppressed.add(vk)
                    self._mask_if_needed(mods)
                    threading.Thread(target=cb, args=(combo,), daemon=True).start()
                    return True

            # 3) Vészleállító – mindig működik, kikapcsolt állapotban is
            if down and self.emergency is not None and (mods, vk) == self.emergency:
                self.suppressed.add(vk)
                self._mask_if_needed(mods)
                if self._recording is not None:  # felvétel közben csak a felvételt szakítja meg
                    self._recording = None
                    return True
                new_state = not self.enabled
                threading.Thread(target=self.set_enabled, args=(new_state,), daemon=True).start()
                return True

            # 4) Makrófelvétel: minden leütést rögzítünk és elnyelünk
            if self._recording is not None:
                key = KEY_BY_VK.get(vk)
                if key is not None:
                    self._recording.append(("down" if down else "up", key.id, time.monotonic()))
                return True

            if not self.enabled:
                return False

            prof = self.profile

            # 5) Átkiosztott gomb felengedése (akkor is, ha közben profilt váltottunk)
            if not down and vk in self.active_remaps:
                target = self.active_remaps.pop(vk)
                if target is not None:
                    self.output.send_key(target, False)
                return True

            # 6) Makró / indító gyorsbillentyű
            if down and not is_mod:
                action = prof.hotkeys.get((mods, vk))
                if action is not None:
                    self.suppressed.add(vk)
                    self._mask_if_needed(mods)
                    self.run_action(action)
                    return True

            # 7) Caps Lock és Windows gomb tiltása
            if vk == VK_CAPITAL and prof.block_capslock:
                return True
            if vk in (VK_LWIN, VK_RWIN) and prof.block_win:
                return True

            # 8) Átkiosztás
            if vk in prof.remaps:
                target = prof.remaps[vk]
                if down:
                    self.active_remaps[vk] = target
                    if target is not None:
                        self.output.send_key(target, True)
                return True

            return False

    def _mask_if_needed(self, mods: frozenset) -> None:
        # Ha Alt vagy Win lenyomva maradt, a felengedésük menüt / Start menüt nyitna,
        # mert a Windows nem látott köztük másik gombot. Egy semleges leütés ezt megakadályozza.
        if "alt" in mods or "win" in mods:
            self.output.send_vk(VK_MASK, True)
            self.output.send_vk(VK_MASK, False)
