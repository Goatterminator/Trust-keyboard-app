import json
import time

import pytest

from trustapp.actions import ActionRunner
from trustapp.app import AppController, resolve_profile
from trustapp.config import ConfigStore, default_config, new_profile, normalize
from trustapp.engine import Engine, compile_profile
from trustapp.hotkeys import HotkeyError, parse_hotkey
from trustapp.keys import KEY_BY_ID, KEYS
from trustapp.platform_dummy import DummyPlatform

VK = {k: KEY_BY_ID[k].vk for k in ("A", "B", "K", "CAPSLOCK", "LWIN", "LCTRL", "LALT", "LSHIFT", "F12", "ESC")}


def make(cfg=None, profile="Alap"):
    cfg = cfg or default_config()
    plat = DummyPlatform()
    actions = []
    eng = Engine(plat, actions.append)
    eng.set_emergency_hotkey(cfg["emergency_hotkey"])
    eng.set_profile(compile_profile(cfg, profile))
    return eng, plat, actions


def tap(eng, name):
    return eng.handle(VK[name], True), eng.handle(VK[name], False)


def test_layout_has_87_keys_unique_ids():
    assert len(KEYS) == 87
    assert len({k.id for k in KEYS}) == 87


def test_hotkey_parse():
    hk = parse_hotkey("Ctrl+Alt+k")
    assert hk.mods == {"ctrl", "alt"} and hk.key == "K"
    assert hk.to_string() == "ctrl+alt+K"
    for bad in ("", "ctrl+alt", "ctrl+FN", "ctrl+LSHIFT", "a+b", "ctrl+nincsilyen"):
        with pytest.raises(HotkeyError):
            parse_hotkey(bad)


def test_passthrough_by_default():
    eng, plat, _ = make()
    assert tap(eng, "A") == (False, False)
    assert plat.sent == []


def test_remap_and_disable():
    cfg = default_config()
    cfg["profiles"]["Alap"]["remaps"] = {"CAPSLOCK": "ESC", "A": "NONE"}
    eng, plat, _ = make(cfg)
    assert tap(eng, "CAPSLOCK") == (True, True)
    assert plat.sent == [("key", "ESC", True), ("key", "ESC", False)]
    plat.sent.clear()
    assert tap(eng, "A") == (True, True)
    assert plat.sent == []


def test_remap_release_survives_profile_switch():
    cfg = default_config()
    cfg["profiles"]["Alap"]["remaps"] = {"A": "B"}
    cfg["profiles"]["Jatek"] = new_profile(["game.exe"])
    cfg["profiles"]["Jatek"]["inherit_default"] = False
    eng, plat, _ = make(cfg)
    assert eng.handle(VK["A"], True)
    eng.set_profile(compile_profile(cfg, "Jatek"))
    assert eng.handle(VK["A"], False)  # a B felengedése nem marad el
    assert plat.sent == [("key", "B", True), ("key", "B", False)]


def test_block_caps_and_win():
    cfg = default_config()
    cfg["profiles"]["Alap"].update(block_capslock=True, block_win=True)
    eng, plat, _ = make(cfg)
    assert tap(eng, "CAPSLOCK") == (True, True)
    assert tap(eng, "LWIN") == (True, True)
    assert tap(eng, "A") == (False, False)


def test_macro_hotkey_triggers_and_suppresses_with_repeat():
    cfg = default_config()
    macro = {"name": "m", "hotkey": "ctrl+K", "steps": [{"type": "tap", "key": "A"}]}
    cfg["profiles"]["Alap"]["macros"] = [macro]
    eng, plat, actions = make(cfg)
    assert eng.handle(VK["LCTRL"], True) is False
    assert eng.handle(VK["K"], True) is True
    assert eng.handle(VK["K"], True) is True  # automatikus ismétlés: nem indul újra
    assert eng.handle(VK["K"], False) is True
    assert eng.handle(VK["LCTRL"], False) is False
    assert len(actions) == 1 and actions[0].data["name"] == "m"
    # Ctrl nélkül a K normál gomb
    assert tap(eng, "K") == (False, False)


def test_alt_hotkey_sends_mask_key():
    cfg = default_config()
    cfg["profiles"]["Alap"]["launchers"] = [{"name": "x", "hotkey": "alt+K", "type": "url", "target": "a"}]
    eng, plat, actions = make(cfg)
    eng.handle(VK["LALT"], True)
    assert eng.handle(VK["K"], True)
    assert ("vk", 0xE8, True) in plat.sent


def test_emergency_disables_everything_and_releases_keys():
    cfg = default_config()
    cfg["profiles"]["Alap"]["remaps"] = {"A": "B"}
    cfg["profiles"]["Alap"]["block_capslock"] = True
    eng, plat, _ = make(cfg)
    assert eng.handle(VK["A"], True)            # B lenyomva
    for m in ("LCTRL", "LALT", "LSHIFT"):
        eng.handle(VK[m], True)
    assert eng.handle(VK["F12"], True) is True  # vészleállító
    time.sleep(0.05)
    assert eng.enabled is False
    assert ("key", "B", False) in plat.sent     # nem ragad be a B
    for m in ("LCTRL", "LALT", "LSHIFT"):
        eng.handle(VK[m], False)
    eng.handle(VK["F12"], False)
    assert tap(eng, "CAPSLOCK") == (False, False)
    # újra lenyomva visszakapcsol
    for m in ("LCTRL", "LALT", "LSHIFT"):
        eng.handle(VK[m], True)
    eng.handle(VK["F12"], True)
    time.sleep(0.05)
    assert eng.enabled is True


def test_inherit_default():
    cfg = default_config()
    cfg["profiles"]["Alap"]["remaps"] = {"A": "B"}
    cfg["profiles"]["Jatek"] = new_profile(["game.exe"])
    cfg["profiles"]["Jatek"]["remaps"] = {"K": "ESC"}
    cp = compile_profile(cfg, "Jatek")
    assert set(cp.remaps) == {VK["A"], VK["K"]}
    cfg["profiles"]["Jatek"]["inherit_default"] = False
    assert set(compile_profile(cfg, "Jatek").remaps) == {VK["K"]}


def test_recording_produces_steps():
    eng, _, _ = make()
    eng.start_recording()
    assert tap(eng, "A") == (True, True)
    eng.handle(VK["B"], True)
    eng.handle(VK["B"], True)  # ismétlés kimarad
    steps = eng.stop_recording(with_delays=False)
    assert steps == [{"type": "down", "key": "A"}, {"type": "up", "key": "A"},
                     {"type": "down", "key": "B"}, {"type": "up", "key": "B"}]


def test_capture_reports_combo():
    eng, _, _ = make()
    got = []
    eng.start_capture(got.append)
    eng.handle(VK["LCTRL"], True)
    assert eng.handle(VK["K"], True) is True
    time.sleep(0.05)
    assert got == ["ctrl+K"]


def test_macro_runner_plays_and_releases():
    plat = DummyPlatform()
    runner = ActionRunner(plat, lambda: [])
    from trustapp.engine import Action
    macro = {"name": "m", "repeat": 2, "steps": [{"type": "down", "key": "A"}, {"type": "text", "text": "é"}]}
    runner.run(Action("macro", macro, "ctrl+K"))
    time.sleep(0.3)
    assert plat.sent.count(("key", "A", True)) == 2
    assert plat.sent[-1] == ("key", "A", False)  # a végén felengedi
    assert ("text", "é") in plat.sent


def test_resolve_profile():
    cfg = default_config()
    cfg["profiles"]["CS"] = new_profile(["cs2.exe"])
    assert resolve_profile(cfg, "CS2.EXE") == "CS"
    assert resolve_profile(cfg, "notepad.exe") == "Alap"
    cfg["auto_switch"] = False
    cfg["active_profile"] = "CS"
    assert resolve_profile(cfg, "notepad.exe") == "CS"


def test_config_roundtrip_and_corrupt(tmp_path):
    p = tmp_path / "c.json"
    st = ConfigStore(p)
    st.load()
    st.data["profiles"]["Alap"]["remaps"]["A"] = "B"
    st.save()
    st2 = ConfigStore(p)
    assert st2.load()["profiles"]["Alap"]["remaps"] == {"A": "B"}
    p.write_text("{ez nem json", encoding="utf-8")
    st3 = ConfigStore(p)
    assert st3.load()["profiles"]["Alap"]["remaps"] == {}
    assert st3.load_warning
    assert normalize({"profiles": "rossz"})["profiles"].keys() == {"Alap"}


def test_controller_start_stop(tmp_path):
    ctl = AppController(ConfigStore(tmp_path / "c.json"), DummyPlatform())
    ctl.start()
    assert ctl.current_profile == "Alap"
    ctl.stop()
    assert json.loads((tmp_path / "c.json").read_text(encoding="utf-8"))["version"] == 1
