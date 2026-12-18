"""
손목 보호 도우미 (Windows 단독 실행)

설치:  pip install pynput pillow
실행:  python wrist_helper.py
"""

import copy
import ctypes
import datetime
import json
import os
import queue
import sys
import threading
import time
import tkinter as tk

from pynput import keyboard

try:
    from PIL import ImageGrab
except Exception:
    ImageGrab = None

IS_WIN = sys.platform == "win32"
APP_NAME = "WristHelper"

BG = "#1b1e25"
PANEL = "#262a33"
CARD = "#323843"
FG = "#e6e9ef"
DIM = "#9aa3b2"
BLUE = "#4e9bff"
YELLOW = "#f4b731"
GREEN = "#3cc864"
RED = "#e5534b"
FONT = ("맑은 고딕", 10)
FONT_B = ("맑은 고딕", 10, "bold")
FONT_S = ("맑은 고딕", 9)
FONT_T = ("맑은 고딕", 14, "bold")

KEYS = {}


def _k(vk, name, scan, ext=False):
    KEYS[vk] = {"name": name, "scan": scan, "ext": ext}


for _i, _sc in enumerate([0x52, 0x4F, 0x50, 0x51, 0x4B, 0x4C, 0x4D, 0x47, 0x48, 0x49]):
    _k(0x60 + _i, f"키패드 {_i}", _sc)
_k(0x6A, "키패드 *", 0x37)
_k(0x6B, "키패드 +", 0x4E)
_k(0x6D, "키패드 -", 0x4A)
_k(0x6E, "키패드 .", 0x53)
_k(0x6F, "키패드 /", 0x35, True)
_k(0x90, "Num Lock", 0x45, True)

for _i, _ch in enumerate("1234567890"):
    _k(0x30 + int(_ch), _ch, 0x02 + _i)
for _row, _start in (("QWERTYUIOP", 0x10), ("ASDFGHJKL", 0x1E), ("ZXCVBNM", 0x2C)):
    for _i, _ch in enumerate(_row):
        _k(ord(_ch), _ch, _start + _i)

_k(0x26, "↑", 0x48, True)
_k(0x28, "↓", 0x50, True)
_k(0x25, "←", 0x4B, True)
_k(0x27, "→", 0x4D, True)
_k(0x20, "Space", 0x39)
_k(0x0D, "Enter", 0x1C)
_k(0x1B, "Esc", 0x01)
_k(0x09, "Tab", 0x0F)
_k(0x08, "Backspace", 0x0E)
_k(0x24, "Home", 0x47, True)
_k(0x23, "End", 0x4F, True)
_k(0x21, "PgUp", 0x49, True)
_k(0x22, "PgDn", 0x51, True)
_k(0x2D, "Insert", 0x52, True)
_k(0x2E, "Delete", 0x53, True)
for _i, _sc in enumerate([0x3B, 0x3C, 0x3D, 0x3E, 0x3F, 0x40, 0x41, 0x42, 0x43, 0x44, 0x57, 0x58]):
    _k(0x70 + _i, f"F{_i + 1}", _sc)
_k(0xA0, "Shift", 0x2A)
_k(0xA1, "오른쪽 Shift", 0x36)
_k(0xA2, "Ctrl", 0x1D)
_k(0xA3, "오른쪽 Ctrl", 0x1D, True)
_k(0xA4, "Alt", 0x38)
_k(0xA5, "오른쪽 Alt", 0x38, True)

VK_NUMLOCK = 0x90
NUMPAD_VKS = set(range(0x60, 0x70))
NUMPAD_CHOICES = [
    (0x60, "키패드 0"), (0x61, "키패드 1"), (0x62, "키패드 2"), (0x63, "키패드 3"),
    (0x64, "키패드 4"), (0x65, "키패드 5"), (0x66, "키패드 6"), (0x67, "키패드 7"),
    (0x68, "키패드 8"), (0x69, "키패드 9"), (0x6F, "키패드 /"), (0x6A, "키패드 *"),
    (0x6D, "키패드 -"), (0x6B, "키패드 +"), (0x6E, "키패드 ."),
]
CTRL_VKS = {0x11, 0xA2, 0xA3}
SHIFT_VKS = {0x10, 0xA0, 0xA1}
ALT_VKS = {0x12, 0xA4, 0xA5}
MOD_VKS = CTRL_VKS | SHIFT_VKS | ALT_VKS | {0x5B, 0x5C}

SEND_LOCK = threading.Lock()


def normalize_mod(vk):
    if vk in CTRL_VKS:
        return 0xA3 if vk == 0xA3 else 0xA2
    if vk in SHIFT_VKS:
        return 0xA1 if vk == 0xA1 else 0xA0
    if vk in ALT_VKS:
        return 0xA5 if vk == 0xA5 else 0xA4
    return vk


def key_name(vk):
    vk = normalize_mod(vk)
    return KEYS.get(vk, {}).get("name") or f"VK{vk:02X}"


def fmt_binding(b):
    if not b:
        return ""
    mods = []
    for m in b.get("mods", []):
        nm = normalize_mod(m)
        if nm not in mods:
            mods.append(nm)
    return " + ".join([key_name(m) for m in mods] + [key_name(b["vk"])])


def key_to_vk(key):
    vk = getattr(key, "vk", None)
    if vk is None:
        vk = getattr(getattr(key, "value", None), "vk", None)
    return vk


KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_SCANCODE = 0x0008
_ULONG_PTR = ctypes.POINTER(ctypes.c_ulong)


class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", ctypes.c_ushort), ("wScan", ctypes.c_ushort),
                ("dwFlags", ctypes.c_ulong), ("time", ctypes.c_ulong),
                ("dwExtraInfo", _ULONG_PTR)]


class _MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", ctypes.c_long), ("dy", ctypes.c_long),
                ("mouseData", ctypes.c_ulong), ("dwFlags", ctypes.c_ulong),
                ("time", ctypes.c_ulong), ("dwExtraInfo", _ULONG_PTR)]


class _HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", ctypes.c_ulong), ("wParamL", ctypes.c_ushort),
                ("wParamH", ctypes.c_ushort)]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("mi", _MOUSEINPUT), ("ki", _KEYBDINPUT), ("hi", _HARDWAREINPUT)]


class _INPUT(ctypes.Structure):
    _fields_ = [("type", ctypes.c_ulong), ("u", _INPUTUNION)]


def _send(vk, scan, flags):
    inp = _INPUT()
    inp.type = 1
    inp.u.ki = _KEYBDINPUT(vk, scan, flags, 0, None)
    return ctypes.windll.user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(inp)) == 1


def key_event(vk, up):
    if not IS_WIN:
        return False
    vk = normalize_mod(vk)
    try:
        if vk == VK_NUMLOCK:
            flags = KEYEVENTF_EXTENDEDKEY | (KEYEVENTF_KEYUP if up else 0)
            ctypes.windll.user32.keybd_event(VK_NUMLOCK, 0x45, flags, 0)
            return True
        info = KEYS.get(vk)
        if info:
            flags = KEYEVENTF_SCANCODE
            if info["ext"]:
                flags |= KEYEVENTF_EXTENDEDKEY
            if up:
                flags |= KEYEVENTF_KEYUP
            ok = _send(0, info["scan"], flags)
            if vk in NUMPAD_VKS:
                _send(vk, 0, KEYEVENTF_KEYUP if up else 0)
            return ok
        return _send(vk, 0, KEYEVENTF_KEYUP if up else 0)
    except Exception:
        return False


def force_up(vk):
    key_event(vk, True)
    if IS_WIN and vk != VK_NUMLOCK:
        try:
            _send(vk, 0, KEYEVENTF_KEYUP)
        except Exception:
            pass


def send_binding(b, hold=0.04):
    if not b:
        return
    mods = []
    for m in b.get("mods", []):
        nm = normalize_mod(m)
        if nm not in mods:
            mods.append(nm)
    with SEND_LOCK:
        try:
            for m in mods:
                key_event(m, False)
            if mods:
                time.sleep(0.03)
            key_event(b["vk"], False)
            time.sleep(hold)
            key_event(b["vk"], True)
        finally:
            for m in reversed(mods):
                force_up(m)


def numlock_is_on():
    if not IS_WIN:
        return False
    try:
        return bool(ctypes.windll.user32.GetKeyState(VK_NUMLOCK) & 1)
    except Exception:
        return False


def numlock_tap():
    key_event(VK_NUMLOCK, False)
    time.sleep(0.03)
    key_event(VK_NUMLOCK, True)


_u32_ready = False


def _u32():
    global _u32_ready
    u = ctypes.windll.user32
    if not _u32_ready:
        u.GetForegroundWindow.restype = ctypes.c_void_p
        u.GetShellWindow.restype = ctypes.c_void_p
        u.GetWindowTextLengthW.argtypes = [ctypes.c_void_p]
        u.GetWindowTextW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_int]
        u.IsWindowVisible.argtypes = [ctypes.c_void_p]
        u.SwitchToThisWindow.argtypes = [ctypes.c_void_p, ctypes.c_bool]
        _u32_ready = True
    return u


def _window_title(u, hwnd):
    n = u.GetWindowTextLengthW(hwnd)
    if n <= 0:
        return ""
    buf = ctypes.create_unicode_buffer(n + 1)
    u.GetWindowTextW(hwnd, buf, n + 1)
    return buf.value


def list_windows():
    if not IS_WIN:
        return []
    out = []
    try:
        u = _u32()
        proto = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

        def cb(hwnd, _lparam):
            if u.IsWindowVisible(hwnd):
                t = _window_title(u, hwnd)
                if t:
                    out.append((hwnd, t))
            return True

        u.EnumWindows(proto(cb), 0)
    except Exception:
        pass
    return out


def foreground_title():
    if not IS_WIN:
        return ""
    try:
        u = _u32()
        hwnd = u.GetForegroundWindow()
        return _window_title(u, hwnd) if hwnd else ""
    except Exception:
        return ""


def game_focused(title):
    return bool(title) and title.casefold() in foreground_title().casefold()


def find_hwnd(title):
    for hwnd, t in list_windows():
        if title.casefold() in t.casefold():
            return hwnd
    return None


def refocus_game(title):
    if not IS_WIN or not title:
        return False
    try:
        u = _u32()
        hwnd = find_hwnd(title)
        if not hwnd:
            return False
        shell = u.GetShellWindow()
        if shell:
            u.SwitchToThisWindow(shell, True)
            time.sleep(0.2)
        u.SwitchToThisWindow(hwnd, True)
        time.sleep(0.25)
        return True
    except Exception:
        return False


def grab(bbox):
    if ImageGrab is None:
        raise RuntimeError("Pillow(ImageGrab)가 없습니다")
    try:
        return ImageGrab.grab(bbox=tuple(bbox), all_screens=True).convert("RGB")
    except TypeError:
        return ImageGrab.grab(bbox=tuple(bbox)).convert("RGB")


def _pixel_matches_bar(r, g, b, kind):
    if kind == "hp":
        return r >= 65 and r >= g * 1.05 and (r - b) >= 18
    if kind == "mp":
        mx = max(r, g, b)
        return mx >= 55 and b >= r * 0.92 and (b >= 65 or (b - r) >= 8)
    return False


def bar_ratio_by_color(img, kind, invert=False):
    """왼쪽->오른쪽 고갈형 게이지 비율(0~1). 하단 밴드 위주 판정."""
    w, h = img.size
    if w <= 0 or h <= 0:
        return 0.0
    px = img.load()
    y_start = int(h * 0.55) if h >= 8 else 0
    y_end = max(y_start + 1, int(h * 0.92))
    band_h = y_end - y_start

    active_cols = 0
    for x in range(w):
        matched_band = 0
        for y in range(y_start, y_end):
            r, g, b = px[x, y][:3]
            if _pixel_matches_bar(r, g, b, kind):
                matched_band += 1
        if matched_band * 3 >= band_h:
            active_cols += 1
    ratio = active_cols / w
    return (1.0 - ratio) if invert else ratio


def dark_stats(img, cols=16, rows=7, thr=50):
    w, h = img.size
    px = img.load()
    dark = 0
    for cy in range(rows):
        for cx in range(cols):
            x = min(w - 1, int((cx + 0.5) * w / cols))
            y = min(h - 1, int((cy + 0.5) * h / rows))
            if max(px[x, y][:3]) <= thr:
                dark += 1
    return dark, cols * rows


def app_dir():
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    folder = os.path.join(base, APP_NAME)
    os.makedirs(folder, exist_ok=True)
    return folder


def _bind(vk, mods=None):
    norm_mods = []
    for m in (mods or []):
        nm = normalize_mod(m)
        if nm not in norm_mods:
            norm_mods.append(nm)
    return {"vk": vk, "mods": norm_mods}


def _rule(thr, interval):
    return {"on": True, "region": None, "ref": None, "key": None,
            "thr": thr, "interval": interval, "invert": False}


def _skill(label, key_vk):
    return {"label": label, "key": _bind(key_vk) if key_vk else None}


DEFAULT = {
    "game_title": "",
    "only_in_game": True,
    "topmost": False,
    "lock_trigger": _bind(0x6D),
    "unlock_trigger": _bind(0x6B),
    "lock_keys": [0x61, 0x63, 0x64, 0x67, 0x68, 0x69],
    "refocus": True,
    "step_ms": 150,
    "buff_toggle": _bind(0x6F),
    "buff_now": True,
    "buffs": [{"on": False, "key": None, "sec": 600} for _ in range(12)],
    "monitor_toggle": _bind(0x6A),
    "rules": {"hp": _rule(70, 0.2), "mp": _rule(50, 1.0), "dark": _rule(80, 0.3)},
    "companion": {
        "on": True,
        "hold_ms": 40,
        "trigger": _bind(0x2E),
        "skills": {
            "paryeok": _skill("파력무참", ord("I")),
            "gwihon": _skill("귀혼추혼소", ord("X")),
            "summon": _skill("동행자 소환", 0x78),
            "power": _skill("공력증강", ord("2")),
            "baekho": _skill("백호의희원첨", ord("D")),
            "aoe": _skill("전체마법", 0x77),
        },
        "delays": {
            "after_paryeok": 300,
            "after_gwihon": 300,
            "after_summon": 100,
            "after_power": 300,
            "after_baekho": 100,
        },
    },
    "all_on": _bind(0x2D),
    "all_off": _bind(0x24),
}


def deep_merge(base, extra):
    out = copy.deepcopy(base)
    if not isinstance(extra, dict):
        return out
    for k, v in extra.items():
        if k in out and isinstance(out[k], dict) and isinstance(v, dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def load_cfg():
    try:
        with open(os.path.join(app_dir(), "settings.json"), encoding="utf-8") as f:
            cfg = deep_merge(DEFAULT, json.load(f))
    except Exception:
        cfg = copy.deepcopy(DEFAULT)
    buffs = cfg.get("buffs", [])
    while len(buffs) < 12:
        buffs.append({"on": False, "key": None, "sec": 600})
    cfg["buffs"] = buffs[:12]
    return cfg


def _safe_float(val, default):
    try:
        v = float(val)
        return v if v > 0 else default
    except Exception:
        return default


class RegionPicker(tk.Toplevel):
    def __init__(self, master, on_done, hint):
        super().__init__(master)
        self.on_done = on_done
        x0, y0 = 0, 0
        w, h = self.winfo_screenwidth(), self.winfo_screenheight()
        if IS_WIN:
            try:
                u = ctypes.windll.user32
                x0, y0, w, h = (u.GetSystemMetrics(76), u.GetSystemMetrics(77),
                                u.GetSystemMetrics(78), u.GetSystemMetrics(79))
            except Exception:
                pass
        self.overrideredirect(True)
        self.geometry(f"{w}x{h}+{x0}+{y0}")
        try:
            self.attributes("-alpha", 0.3)
        except tk.TclError:
            pass
        self.attributes("-topmost", True)
        self.cv = tk.Canvas(self, bg="black", highlightthickness=0, cursor="crosshair")
        self.cv.pack(fill="both", expand=True)
        self.cv.create_text(w // 2, 60, text=hint + "   (취소: Esc)", fill="white",
                            font=("맑은 고딕", 16, "bold"))
        self.rect = None
        self.start = None
        self.cv.bind("<ButtonPress-1>", self._press)
        self.cv.bind("<B1-Motion>", self._drag)
        self.cv.bind("<ButtonRelease-1>", self._release)
        self.bind("<Escape>", lambda e: self._finish(None))
        self.focus_force()

    def _press(self, e):
        self.start = (e.x_root, e.y_root, e.x, e.y)

    def _drag(self, e):
        if not self.start:
            return
        if self.rect:
            self.cv.delete(self.rect)
        self.rect = self.cv.create_rectangle(self.start[2], self.start[3], e.x, e.y,
                                             outline="#00ff66", width=2)

    def _release(self, e):
        if not self.start:
            return
        x1, y1 = self.start[0], self.start[1]
        x2, y2 = e.x_root, e.y_root
        box = (min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2))
        self._finish(None if (box[2] - box[0] < 3 or box[3] - box[1] < 2) else box)

    def _finish(self, box):
        self.destroy()
        self.on_done(box)


class KeyChip(tk.Frame):
    def __init__(self, master, app, getter, setter, mods=False, numpad_only=False,
                 empty="키 지정", style="blue", clearable=False):
        super().__init__(master, bg=master["bg"])
        self.app, self.getter, self.setter = app, getter, setter
        self.mods, self.numpad_only = mods, numpad_only
        self.empty, self.style = empty, style
        self.btn = tk.Button(self, command=self.start, relief="flat", bd=0, font=FONT_B,
                             padx=8, pady=3, cursor="hand2")
        self.btn.pack(side="left")
        if clearable:
            tk.Button(self, text="×", command=self.clear, relief="flat", bd=0, font=FONT,
                      bg=master["bg"], fg=DIM, activebackground=master["bg"],
                      activeforeground=FG, cursor="hand2").pack(side="left", padx=(2, 0))
        self.refresh()

    def refresh(self):
        b = self.getter()
        if b:
            bg, fg = (BLUE, "#04142b") if self.style == "blue" else (CARD, FG)
            self.btn.config(text=fmt_binding(b), bg=bg, fg=fg, activebackground=bg)
        else:
            self.btn.config(text=self.empty, bg=CARD, fg=DIM, activebackground=CARD)

    def start(self):
        self.btn.config(text="키를 누르세요…", bg=YELLOW, fg="#2b1d00", activebackground=YELLOW)
        self.app.begin_capture(self._done, self.refresh, self.mods, self.numpad_only)

    def _done(self, b):
        self.setter(b)
        self.refresh()

    def clear(self):
        self.setter(None)
        self.refresh()


class App:
    def __init__(self, root):
        self.root = root
        root.title("손목 보호 도우미")
        root.configure(bg=BG)
        self.cfg = load_cfg()

        self.pressed = set()
        self.capture_req = None
        self.lock_busy = threading.Lock()
        self.comp_busy = threading.Lock()
        self.q = queue.Queue()
        self.log_lock = threading.Lock()
        self.log_text = None
        self.locked = False
        self.buff_on = False
        self.mon_on = False
        self.buff_thread = None
        self.mon_thread = None
        self.chips = []
        self.meter = {}
        self._warned_game = 0.0
        self._last_heal_log = {}
        self.alive = True
        self.collapsed = False

        self._build_ui()
        self._apply_topmost()

        kwargs = {"win32_event_filter": self._win_filter} if IS_WIN else {}
        self.listener = keyboard.Listener(on_press=self._on_press,
                                          on_release=self._on_release, **kwargs)
        self.listener.daemon = True
        self.listener.start()

        self._pump()
        self.root.after(30000, self._autosave)
        root.protocol("WM_DELETE_WINDOW", self._on_close)
        if not self.cfg["game_title"]:
            self.log("먼저 '창 고르기'로 게임 창을 골라 주세요.")

    def ui(self, fn, *a):
        self.q.put((fn, a))

    def _pump(self):
        try:
            while True:
                fn, a = self.q.get_nowait()
                try:
                    fn(*a)
                except Exception as e:
                    print("UI error:", e)
        except queue.Empty:
            pass
        if self.alive:
            self.root.after(50, self._pump)

    def log(self, msg):
        line = f"{datetime.datetime.now():%H:%M:%S} {msg}"
        try:
            with self.log_lock:
                with open(os.path.join(app_dir(), "helper.log"), "a", encoding="utf-8") as f:
                    f.write(line + "\n")
        except Exception:
            pass
        self.ui(self._append_log, line)

    def _append_log(self, line):
        if self.log_text is None:
            return
        t = self.log_text
        t.config(state="normal")
        t.insert("end", line + "\n")
        if int(t.index("end-1c").split(".")[0]) > 300:
            t.delete("1.0", "50.0")
        t.see("end")
        t.config(state="disabled")

    def save(self):
        try:
            with open(os.path.join(app_dir(), "settings.json"), "w", encoding="utf-8") as f:
                json.dump(self.cfg, f, ensure_ascii=False, indent=2)
            return True
        except Exception:
            return False

    def _autosave(self):
        self.save()
        if self.alive:
            self.root.after(30000, self._autosave)

    def _on_close(self):
        self.alive = False
        self.buff_on = False
        self.mon_on = False
        self.save()
        try:
            self.listener.stop()
        except Exception:
            pass
        self.root.destroy()

    def hotkeys_allowed(self):
        if not self.cfg["only_in_game"] or not self.cfg["game_title"]:
            return True
        return game_focused(self.cfg["game_title"])

    def can_auto_send(self):
        title = self.cfg["game_title"]
        if not title:
            if time.time() - self._warned_game > 10:
                self._warned_game = time.time()
                self.log("게임 창을 먼저 골라 주세요.")
            return False
        return game_focused(title)

    def run_task(self, gate, fn, *a):
        def worker():
            if not gate.acquire(blocking=False):
                return
            try:
                fn(*a)
            except Exception as e:
                self.log(f"오류: {e}")
            finally:
                gate.release()
        threading.Thread(target=worker, daemon=True).start()

    def _win_filter(self, msg, data):
        return not (data.flags & 0x10)

    def begin_capture(self, done, cancel, mods, numpad_only):
        old = self.capture_req
        if old:
            self.ui(old["cancel"])
        self.capture_req = {"done": done, "cancel": cancel, "mods": mods,
                            "numpad_only": numpad_only}

    def _active_mods(self):
        mods = []
        for vk in self.pressed:
            if vk in MOD_VKS:
                nm = normalize_mod(vk)
                if nm not in mods:
                    mods.append(nm)
        return sorted(mods)

    def _on_press(self, key):
        vk = key_to_vk(key)
        if vk is None:
            return
        repeat = vk in self.pressed
        self.pressed.add(vk)
        if repeat:
            return

        cap = self.capture_req
        if cap is not None:
            if vk == 0x1B:
                self.capture_req = None
                self.ui(cap["cancel"])
                return
            if vk in MOD_VKS:
                return
            if cap["numpad_only"] and vk not in NUMPAD_VKS:
                self.log("넘패드 키를 눌러 주세요.")
                return
            mods = self._active_mods() if cap["mods"] else []
            self.capture_req = None
            self.ui(cap["done"], {"vk": vk, "mods": mods})
            return

        self._handle_hotkeys(vk)

    def _on_release(self, key):
        vk = key_to_vk(key)
        if vk is not None:
            self.pressed.discard(vk)

    def _match(self, b, vk):
        if not b or b["vk"] != vk:
            return False
        req = {normalize_mod(m) for m in b.get("mods", [])}
        cur = {normalize_mod(m) for m in self._active_mods()}
        return req <= cur

    def _handle_hotkeys(self, vk):
        c = self.cfg
        if not self.hotkeys_allowed():
            return
        if self._match(c["lock_trigger"], vk):
            self.run_task(self.lock_busy, self.act_lock)
        elif self._match(c["unlock_trigger"], vk):
            self.run_task(self.lock_busy, self.act_unlock)
        elif self._match(c["companion"]["trigger"], vk) and c["companion"]["on"]:
            self.run_task(self.comp_busy, self.act_companion)
        elif self._match(c["buff_toggle"], vk):
            self.ui(self.toggle_buff)
        elif self._match(c["monitor_toggle"], vk):
            self.ui(self.toggle_monitor)
        elif self._match(c["all_on"], vk):
            self.ui(self.all_on)
        elif self._match(c["all_off"], vk):
            self.ui(self.all_off)

    def act_lock(self):
        keys = list(self.cfg["lock_keys"])
        if not keys:
            self.log("걸 키가 없습니다.")
            return
        step = max(0.03, _safe_float(self.cfg["step_ms"], 150) / 1000)
        refocused = refocus_game(self.cfg["game_title"]) if self.cfg["refocus"] else False
        if refocused:
            time.sleep(step)
        if not numlock_is_on():
            numlock_tap()
            time.sleep(step)
        with SEND_LOCK:
            for vk in keys:
                force_up(vk)
            time.sleep(step)
            for vk in keys:
                key_event(vk, False)
                time.sleep(step)
            numlock_tap()
            time.sleep(step)
            for vk in keys:
                key_event(vk, True)
                time.sleep(step)
            numlock_tap()
        self.locked = True
        self.log("넘락을 걸었습니다.")

    def act_unlock(self):
        keys = list(self.cfg["lock_keys"])
        step = max(0.03, _safe_float(self.cfg["step_ms"], 150) / 1000)
        if self.cfg["refocus"]:
            refocus_game(self.cfg["game_title"])
            time.sleep(step)
        if not numlock_is_on():
            numlock_tap()
            time.sleep(step)
        with SEND_LOCK:
            for vk in keys:
                force_up(vk)
                time.sleep(0.02)
        self.locked = False
        self.log("넘락을 풀었습니다.")

    def act_companion(self):
        if not self.can_auto_send():
            self.log("동행자 소환: 게임 창이 맨 앞일 때만 실행됩니다.")
            return
        comp = copy.deepcopy(self.cfg["companion"])
        hold = max(0.02, _safe_float(comp["hold_ms"], 40) / 1000)
        d = comp["delays"]
        sk = comp["skills"]

        time.sleep(0.05)
        with SEND_LOCK:
            for m in (0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5):
                force_up(m)

        def run_skill(key_name_id, after_ms):
            item = sk[key_name_id]
            if item["key"]:
                self.log(f"[소환] {item['label']} -> {fmt_binding(item['key'])}")
                send_binding(item["key"], hold=hold)
            time.sleep(max(0.02, _safe_float(after_ms, 100) / 1000))

        run_skill("paryeok", d["after_paryeok"])
        run_skill("gwihon", d["after_gwihon"])
        run_skill("summon", d["after_summon"])
        run_skill("power", d["after_power"])
        run_skill("baekho", d["after_baekho"])
        if sk["aoe"]["key"]:
            self.log(f"[소환] {sk['aoe']['label']} -> {fmt_binding(sk['aoe']['key'])}")
            send_binding(sk["aoe"]["key"], hold=hold)
        self.log("동행자 소환 + 전체마법 완료")

    def test_key(self, b):
        if not b:
            self.log("키를 먼저 지정해 주세요.")
            return
        self.log(f"2초 뒤에 {fmt_binding(b)} 키를 누릅니다.")
        time.sleep(2)
        if self.can_auto_send():
            send_binding(b)
            self.log(f"키 시험 완료: {fmt_binding(b)}")
        else:
            self.log("게임 창이 앞에 없어서 키를 보내지 않았습니다.")

    def toggle_buff(self):
        self.buff_on = not self.buff_on
        if self.buff_on and not (self.buff_thread and self.buff_thread.is_alive()):
            self.buff_thread = threading.Thread(target=self.buff_loop, daemon=True)
            self.buff_thread.start()
        self.log("버프를 켰습니다." if self.buff_on else "버프를 껐습니다.")
        self.refresh_run_state()

    def toggle_monitor(self):
        self.mon_on = not self.mon_on
        if self.mon_on:
            if ImageGrab is None:
                self.log("Pillow가 없어서 감시를 켤 수 없습니다.")
                self.mon_on = False
            elif not any(r["on"] and r["region"] for r in self.cfg["rules"].values()):
                self.log("지정된 감시 영역이 없습니다.")
                self.mon_on = False
            elif not (self.mon_thread and self.mon_thread.is_alive()):
                self.mon_thread = threading.Thread(target=self.monitor_loop, daemon=True)
                self.mon_thread.start()
        self.log("체력·마력·시력 감시를 켰습니다." if self.mon_on else "체력·마력·시력 감시를 껐습니다.")
        self.refresh_run_state()

    def all_on(self):
        if not self.buff_on:
            self.toggle_buff()
        if not self.mon_on:
            self.toggle_monitor()

    def all_off(self):
        if self.buff_on:
            self.toggle_buff()
        if self.mon_on:
            self.toggle_monitor()

    def buff_loop(self):
        due = {}
        last_skip_log = 0.0
        while self.buff_on:
            try:
                now = time.time()
                buffs = copy.deepcopy(self.cfg["buffs"])
                buff_now = bool(self.cfg.get("buff_now", True))
                for i, row in enumerate(buffs):
                    if row["on"] and row["key"] and i not in due:
                        due[i] = now if buff_now else now + _safe_float(row["sec"], 600)
                for i in list(due.keys()):
                    row = buffs[i]
                    if not (row["on"] and row["key"]):
                        due.pop(i, None)
                        continue
                    if now >= due[i]:
                        if not self.can_auto_send():
                            if now - last_skip_log > 5:
                                last_skip_log = now
                                self.log("[버프] 게임 창 비활성으로 보류")
                            due[i] = now + 1
                            continue
                        send_binding(row["key"])
                        due[i] = time.time() + _safe_float(row["sec"], 600)
                        time.sleep(0.15)
            except Exception as e:
                self.log(f"[버프] 루프 오류: {e}")
            time.sleep(0.2)

    def monitor_loop(self):
        last = {"mp": 0.0, "hp": 0.0, "dark": 0.0}
        last_ui = 0.0
        last_skip_log = 0.0
        while self.mon_on:
            try:
                texts = {}
                hits = []
                rules = copy.deepcopy(self.cfg["rules"])
                now = time.time()
                for kind in ("hp", "mp", "dark"):
                    r = rules[kind]
                    if not (r["on"] and r["region"]):
                        continue
                    try:
                        img = grab(r["region"])
                        if kind == "dark":
                            d, t = dark_stats(img)
                            pct_dark = d * 100 / t
                            texts[kind] = f"검정 {pct_dark:.0f}%"
                            hit = pct_dark > _safe_float(r["thr"], 80)
                        else:
                            pct = bar_ratio_by_color(img, kind, invert=bool(r.get("invert", False))) * 100
                            texts[kind] = f"{pct:.0f}%"
                            hit = pct < _safe_float(r["thr"], 50)
                    except Exception as e:
                        texts[kind] = "캡처 실패"
                        if now - last_skip_log > 5:
                            last_skip_log = now
                            self.log(f"[감시] {kind} 캡처 오류: {e}")
                        continue
                    if hit and r["key"] and now - last[kind] >= _safe_float(r["interval"], 0.3):
                        hits.append(kind)
                for kind in hits:
                    r = rules[kind]
                    if not self.can_auto_send():
                        if time.time() - last_skip_log > 5:
                            last_skip_log = time.time()
                            self.log(f"[감시] 게임 창 비활성으로 {kind.upper()} 키 보류")
                        continue
                    send_binding(r["key"])
                    last[kind] = time.time()
                    if time.time() - self._last_heal_log.get(kind, 0) > 3:
                        self._last_heal_log[kind] = time.time()
                        self.log(f"{kind.upper()} 회복 키({fmt_binding(r['key'])}) 입력 ({texts.get(kind, '')})")
                if time.time() - last_ui > 0.3:
                    last_ui = time.time()
                    self.ui(self.show_meters, texts)
            except Exception as e:
                self.log(f"[감시] 루프 오류: {e}")
            time.sleep(0.1)
        self.ui(self.show_meters, {})

    def card(self, parent, title, hint=""):
        outer = tk.Frame(parent, bg=BG)
        head = tk.Frame(outer, bg=BG)
        head.pack(fill="x")
        tk.Label(head, text=title, bg=BG, fg=FG, font=FONT_B).pack(side="left")
        if hint:
            tk.Label(head, text=hint, bg=BG, fg=DIM, font=FONT_S).pack(side="right")
        body = tk.Frame(outer, bg=PANEL, padx=10, pady=8)
        body.pack(fill="x", pady=(3, 0))
        return outer, body

    def button(self, parent, text, cmd, bg=CARD, fg=FG, **kw):
        return tk.Button(parent, text=text, command=cmd, bg=bg, fg=fg, activebackground=bg,
                         activeforeground=fg, relief="flat", bd=0, font=FONT_B, padx=8,
                         pady=3, cursor="hand2", **kw)

    def toggle(self, parent, getter, setter, on="켬", off="끔"):
        b = tk.Button(parent, relief="flat", bd=0, font=FONT_B, width=4, cursor="hand2")

        def refresh():
            v = getter()
            b.config(text=on if v else off, bg=GREEN if v else CARD,
                     fg="#08210f" if v else DIM, activebackground=GREEN if v else CARD)

        def click():
            setter(not getter())
            refresh()

        b.config(command=click)
        refresh()
        return b

    def chip(self, parent, getter, setter, **kw):
        c = KeyChip(parent, self, getter, setter, **kw)
        self.chips.append(c)
        return c

    def entry(self, parent, d, key, cast, width=5):
        var = tk.StringVar(value=str(d[key]))

        def changed(*_):
            try:
                d[key] = cast(var.get())
            except ValueError:
                pass

        var.trace_add("write", changed)
        return tk.Entry(parent, textvariable=var, width=width, bg=CARD, fg=FG,
                        insertbackground=FG, relief="flat", justify="center", font=FONT)

    def setter_for(self, d, key):
        return lambda v: d.__setitem__(key, v)

    def _build_ui(self):
        c = self.cfg
        root = self.root

        head = tk.Frame(root, bg=BG)
        head.pack(fill="x", padx=14, pady=(10, 6))
        tk.Label(head, text="손목 보호 도우미", bg=BG, fg=FG, font=FONT_T).pack(side="left")
        self.state_dot = tk.Label(head, text="대기 중 ●", bg=BG, fg=DIM, font=FONT_B)
        self.state_dot.pack(side="right")
        self.collapse_btn = self.button(head, "접기", self.toggle_collapse)
        self.collapse_btn.pack(side="right", padx=4)
        self.top_btn = self.toggle(head, lambda: c["topmost"], self._set_topmost,
                                   on="항상 위", off="항상 위")
        self.top_btn.config(width=7)
        self.top_btn.pack(side="right", padx=4)
        self.only_btn = self.toggle(head, lambda: c["only_in_game"], self._set_only,
                                    on="단축키: 게임 창에서만", off="단축키: 어디서나")
        self.only_btn.config(width=18)
        self.only_btn.pack(side="right", padx=4)

        self.body = tk.Frame(root, bg=BG)
        self.body.pack(fill="both", expand=True, padx=14)
        left = tk.Frame(self.body, bg=BG)
        mid = tk.Frame(self.body, bg=BG)
        right = tk.Frame(self.body, bg=BG)
        left.grid(row=0, column=0, sticky="n", padx=(0, 8))
        mid.grid(row=0, column=1, sticky="n", padx=8)
        right.grid(row=0, column=2, sticky="n", padx=(8, 0))

        self._build_left(left)
        self._build_mid(mid)
        self._build_right(right)

        self.bottom = tk.Frame(root, bg=BG)
        self.bottom.pack(fill="x", padx=14, pady=(10, 12))
        self.button(self.bottom, "지금 실행 (넘락 걸기)",
                    lambda: self.run_task(self.lock_busy, self.act_lock), bg=YELLOW, fg="#2b1d00"
                    ).pack(side="left", fill="x", expand=True, ipady=8, padx=(0, 8))
        self.button(self.bottom, "전체 켜기", self.all_on, bg=GREEN, fg="#08210f"
                    ).pack(side="left", ipady=8, padx=2)
        self.chip(self.bottom, lambda: c["all_on"], self.setter_for(c, "all_on"),
                  style="dark", clearable=True).pack(side="left", padx=(2, 10))
        self.button(self.bottom, "전체 끄기", self.all_off, bg=RED, fg="#ffffff"
                    ).pack(side="left", ipady=8, padx=2)
        self.chip(self.bottom, lambda: c["all_off"], self.setter_for(c, "all_off"),
                  style="dark", clearable=True).pack(side="left", padx=2)

    def _set_topmost(self, v):
        self.cfg["topmost"] = v
        self._apply_topmost()

    def _apply_topmost(self):
        try:
            self.root.attributes("-topmost", bool(self.cfg["topmost"]))
        except tk.TclError:
            pass

    def _set_only(self, v):
        self.cfg["only_in_game"] = v

    def toggle_collapse(self):
        if not self.collapsed:
            self.collapsed = True
            self.body.pack_forget()
            self.bottom.pack_forget()
            self.collapse_btn.config(text="펴기")
        else:
            self.collapsed = False
            self.body.pack(fill="both", expand=True, padx=14)
            self.bottom.pack(fill="x", padx=14, pady=(10, 12))
            self.collapse_btn.config(text="접기")

    def refresh_run_state(self):
        on = self.buff_on or self.mon_on
        parts = [p for p, flag in (("버프", self.buff_on), ("감시", self.mon_on)) if flag]
        self.state_dot.config(text=("작동 중 (" + "·".join(parts) + ") ●") if on else "대기 중 ●",
                              fg=GREEN if on else DIM)
        self.buff_run_btn.config(
            text="버프 끄기  (지금 켜져 있음)" if self.buff_on else "버프 켜기  (지금 꺼져 있음)",
            bg=GREEN if self.buff_on else CARD, fg="#08210f" if self.buff_on else FG)
        self.mon_run_btn.config(
            text="감시 끄기  (지금 켜져 있음)" if self.mon_on else "감시 켜기  (지금 꺼져 있음)",
            bg=GREEN if self.mon_on else CARD, fg="#08210f" if self.mon_on else FG)

    def _build_left(self, parent):
        c = self.cfg
        outer, body = self.card(parent, "게임 창")
        outer.pack(fill="x", pady=(0, 8))
        self.game_label = tk.Label(body, text=c["game_title"] or "고르지 않음", bg=PANEL, fg=FG, font=FONT)
        self.game_label.pack(side="left")
        self.button(body, "창 고르기", self.pick_window).pack(side="right")

        outer, body = self.card(parent, "작동 키", "거는 키 · 푸는 키")
        outer.pack(fill="x", pady=(0, 8))
        r1 = tk.Frame(body, bg=PANEL)
        r1.pack(fill="x", pady=2)
        tk.Label(r1, text="거는 키", bg=PANEL, fg=DIM, font=FONT).pack(side="left", padx=(0, 8))
        self.chip(r1, lambda: c["lock_trigger"], self.setter_for(c, "lock_trigger")).pack(side="left")
        r2 = tk.Frame(body, bg=PANEL)
        r2.pack(fill="x", pady=2)
        tk.Label(r2, text="푸는 키", bg=PANEL, fg=DIM, font=FONT).pack(side="left", padx=(0, 8))
        self.chip(r2, lambda: c["unlock_trigger"], self.setter_for(c, "unlock_trigger"),
                  clearable=True).pack(side="left")
        self.button(r2, "지금 풀기", lambda: self.run_task(self.lock_busy, self.act_unlock)).pack(side="right")

        outer, body = self.card(parent, "걸 키", "눌러서 변경 · × 로 삭제")
        outer.pack(fill="x", pady=(0, 8))
        self.lock_frame = tk.Frame(body, bg=PANEL)
        self.lock_frame.pack(fill="x")
        self.rebuild_lockkeys()

        outer, body = self.card(parent, "로그")
        outer.pack(fill="x")
        self.log_text = tk.Text(body, height=10, width=42, bg="#14161c", fg=FG, relief="flat",
                                font=("Consolas", 9), wrap="word", state="disabled")
        self.log_text.pack(fill="x")

    def rebuild_lockkeys(self):
        for w in self.lock_frame.winfo_children():
            w.destroy()
        keys = self.cfg["lock_keys"]
        col = row = 0
        for idx, vk in enumerate(keys):
            cell = tk.Frame(self.lock_frame, bg=CARD)
            cell.grid(row=row, column=col, padx=3, pady=3, sticky="ew")
            tk.Button(cell, text=key_name(vk), command=lambda i=idx: self.replace_lockkey(i),
                      relief="flat", bd=0, font=FONT_B, bg=CARD, fg=FG, padx=8, pady=3).pack(side="left")
            tk.Button(cell, text="×", command=lambda i=idx: self.remove_lockkey(i),
                      relief="flat", bd=0, font=FONT, bg=CARD, fg=DIM, padx=4).pack(side="left")
            col += 1
            if col == 3:
                col, row = 0, row + 1
        tk.Button(self.lock_frame, text="+ 키 추가", command=self.add_lockkey, relief="flat",
                  bd=0, font=FONT, bg=PANEL, fg=DIM, pady=3).grid(row=row, column=col, padx=3, pady=3)

    def add_lockkey(self):
        def done(b):
            if b["vk"] not in self.cfg["lock_keys"]:
                self.cfg["lock_keys"].append(b["vk"])
            self.rebuild_lockkeys()
        self.begin_capture(done, self.rebuild_lockkeys, False, True)

    def replace_lockkey(self, idx):
        def done(b):
            self.cfg["lock_keys"][idx] = b["vk"]
            self.rebuild_lockkeys()
        self.begin_capture(done, self.rebuild_lockkeys, False, True)

    def remove_lockkey(self, idx):
        self.cfg["lock_keys"].pop(idx)
        self.rebuild_lockkeys()

    def pick_window(self):
        wins = [(h, t) for h, t in list_windows() if t != self.root.title()]
        top = tk.Toplevel(self.root)
        top.title("게임 창 고르기")
        top.configure(bg=BG)
        top.attributes("-topmost", True)
        lb = tk.Listbox(top, width=60, height=16, bg=PANEL, fg=FG, relief="flat", font=FONT)
        lb.pack(padx=10, pady=10)
        for _h, t in wins:
            lb.insert("end", t)

        def choose(_e=None):
            sel = lb.curselection()
            if not sel:
                return
            title = wins[sel[0]][1]
            self.cfg["game_title"] = title
            self.game_label.config(text=title)
            self.log(f"게임 창: {title}")
            top.destroy()

        lb.bind("<Double-Button-1>", choose)
        self.button(top, "선택", choose, bg=BLUE, fg="#04142b").pack(pady=(0, 10))

    def _build_mid(self, parent):
        c = self.cfg
        outer, body = self.card(parent, "버프", "정해진 초마다 키 한 번")
        outer.pack(fill="x", pady=(0, 8))
        r = tk.Frame(body, bg=PANEL)
        r.pack(fill="x", pady=(0, 6))
        tk.Label(r, text="켜고 끄는 키", bg=PANEL, fg=DIM, font=FONT).pack(side="left", padx=(0, 8))
        self.chip(r, lambda: c["buff_toggle"], self.setter_for(c, "buff_toggle"), clearable=True).pack(side="left")
        tk.Label(r, text="켤 때 바로", bg=PANEL, fg=DIM, font=FONT).pack(side="left", padx=(12, 6))
        self.toggle(r, lambda: c["buff_now"], self.setter_for(c, "buff_now")).pack(side="left")

        for row in c["buffs"]:
            line = tk.Frame(body, bg=PANEL)
            line.pack(fill="x", pady=2)
            self.toggle(line, lambda row=row: row["on"], self.setter_for(row, "on")).pack(side="left")
            self.chip(line, lambda row=row: row["key"], self.setter_for(row, "key"),
                      mods=True, style="dark", clearable=True).pack(side="left", padx=6)
            tk.Frame(line, bg=PANEL).pack(side="left", expand=True)
            self.entry(line, row, "sec", int, 5).pack(side="left")
            tk.Label(line, text="초마다", bg=PANEL, fg=DIM, font=FONT_S).pack(side="left", padx=(4, 0))

        self.buff_run_btn = self.button(body, "", self.toggle_buff)
        self.buff_run_btn.pack(fill="x", pady=(8, 0), ipady=4)

        comp = c["companion"]
        outer, body = self.card(parent, "동행자 소환 + 전체마법", "실행 키·스킬 이름 수정 가능")
        outer.pack(fill="x", pady=(8, 0))

        top = tk.Frame(body, bg=PANEL)
        top.pack(fill="x", pady=(0, 4))
        self.toggle(top, lambda: comp["on"], self.setter_for(comp, "on"), on="사용", off="끔").pack(side="left")
        tk.Label(top, text="누름 유지", bg=PANEL, fg=DIM, font=FONT_S).pack(side="left", padx=(8, 2))
        self.entry(top, comp, "hold_ms", int, 4).pack(side="left")
        tk.Label(top, text="ms", bg=PANEL, fg=DIM, font=FONT_S).pack(side="left", padx=(2, 8))
        self.button(top, "지금 실행", lambda: self.run_task(self.comp_busy, self.act_companion)).pack(side="right")

        trig = tk.Frame(body, bg=PANEL)
        trig.pack(fill="x", pady=(0, 6))
        tk.Label(trig, text="실행 키", bg=PANEL, fg=FG, font=FONT_B, width=12, anchor="w").pack(side="left")
        self.chip(trig, lambda: comp["trigger"], self.setter_for(comp, "trigger"),
                  mods=True, clearable=True).pack(side="left")

        order = [
            ("paryeok", "after_paryeok", "파력 후"),
            ("gwihon", "after_gwihon", "귀혼 후"),
            ("summon", "after_summon", "소환 후"),
            ("power", "after_power", "공력 후"),
            ("baekho", "after_baekho", "백호 후"),
            ("aoe", None, None),
        ]
        delays = comp["delays"]
        for sk_key, d_key, d_label in order:
            item = comp["skills"][sk_key]
            row = tk.Frame(body, bg=PANEL)
            row.pack(fill="x", pady=1)
            nvar = tk.StringVar(value=item["label"])
            nvar.trace_add("write", lambda *_, it=item, v=nvar: it.__setitem__("label", v.get()))
            tk.Entry(row, textvariable=nvar, width=13, bg=CARD, fg=FG, relief="flat",
                     font=FONT_S).pack(side="left", padx=(0, 4))
            self.chip(row, lambda it=item: it["key"], lambda v, it=item: it.__setitem__("key", v),
                      mods=True, style="dark", clearable=True).pack(side="left")
            if d_key:
                tk.Label(row, text=d_label, bg=PANEL, fg=DIM, font=FONT_S).pack(side="left", padx=(6, 2))
                self.entry(row, delays, d_key, int, 4).pack(side="left")

    def _build_right(self, parent):
        c = self.cfg
        outer, body = self.card(parent, "체력·마력·시력", "Ctrl+패드 버튼 지원")
        outer.pack(fill="x")
        r = tk.Frame(body, bg=PANEL)
        r.pack(fill="x", pady=(0, 6))
        tk.Label(r, text="켜고 끄는 키", bg=PANEL, fg=DIM, font=FONT).pack(side="left", padx=(0, 8))
        self.chip(r, lambda: c["monitor_toggle"], self.setter_for(c, "monitor_toggle"), clearable=True).pack(side="left")

        self._build_rule(body, "hp", "체력이 낮으면 (빨간 막대)", RED, "막대 지정", True)
        self._build_rule(body, "mp", "마력이 낮으면 (파란 막대)", BLUE, "막대 지정", True)
        self._build_rule(body, "dark", "어두워지면 (시력회복)", "#b58cff", "그림 칸 지정", False)

        self.mon_run_btn = self.button(body, "", self.toggle_monitor)
        self.mon_run_btn.pack(fill="x", pady=(8, 0), ipady=4)

    def _build_rule(self, parent, kind, title, color, region_text, is_bar):
        r = self.cfg["rules"][kind]
        box = tk.Frame(parent, bg=PANEL, highlightthickness=1, highlightbackground=CARD)
        box.pack(fill="x", pady=4)
        inner = tk.Frame(box, bg=PANEL, padx=8, pady=6)
        inner.pack(fill="x")

        l1 = tk.Frame(inner, bg=PANEL)
        l1.pack(fill="x")
        self.toggle(l1, lambda: r["on"], self.setter_for(r, "on")).pack(side="left")
        tk.Label(l1, text=title, bg=PANEL, fg=color, font=FONT_B).pack(side="left", padx=8)
        meter = tk.Label(l1, text="", bg=PANEL, fg=FG, font=FONT_B)
        meter.pack(side="right")

        l2 = tk.Frame(inner, bg=PANEL)
        l2.pack(fill="x", pady=4)
        ok = tk.Label(l2, text="", bg=PANEL, fg=GREEN, font=FONT_S)

        def refresh_ok():
            ok.config(text="지정됨 ✔" if r["region"] else "지정 안 됨",
                      fg=GREEN if r["region"] else DIM)

        self.button(l2, region_text, lambda: self.pick_region(kind, is_bar, refresh_ok)).pack(side="left")
        ok.pack(side="left", padx=6)
        refresh_ok()
        if is_bar:
            inv_var = tk.BooleanVar(value=bool(r.get("invert", False)))
            inv_var.trace_add("write", lambda *_, rule=r, v=inv_var: rule.__setitem__("invert", bool(v.get())))
            tk.Checkbutton(l2, text="반전", variable=inv_var, bg=PANEL, fg=DIM, selectcolor=CARD,
                           activebackground=PANEL, font=FONT_S).pack(side="left")

        chip = self.chip(l2, lambda: r["key"], self.setter_for(r, "key"), mods=True, style="dark",
                         clearable=True)
        chip.pack(side="right")

        def open_ctrl_numpad():
            menu = tk.Menu(self.root, tearoff=0, bg=PANEL, fg=FG, activebackground=BLUE,
                           activeforeground="#04142b", font=FONT_S)
            for vk, label in NUMPAD_CHOICES:
                def pick(v=vk):
                    r["key"] = _bind(v, [0xA2])
                    chip.refresh()
                menu.add_command(label=f"Ctrl + {label}", command=pick)
            menu.tk_popup(ctrl_btn.winfo_rootx(), ctrl_btn.winfo_rooty() + ctrl_btn.winfo_height())

        ctrl_btn = self.button(l2, "Ctrl+패드", open_ctrl_numpad, bg=CARD, fg=FG)
        ctrl_btn.pack(side="right", padx=(0, 4))

        l3 = tk.Frame(inner, bg=PANEL)
        l3.pack(fill="x")
        self.entry(l3, r, "thr", int, 4).pack(side="left")
        tk.Label(l3, text="% 아래면 누르고," if is_bar else "% 넘게 검으면,",
                 bg=PANEL, fg=DIM, font=FONT_S).pack(side="left", padx=4)
        self.entry(l3, r, "interval", float, 4).pack(side="left")
        tk.Label(l3, text="초 간격", bg=PANEL, fg=DIM, font=FONT_S).pack(side="left", padx=4)
        self.button(l3, "키 시험", lambda: threading.Thread(target=self.test_key, args=(r["key"],), daemon=True).start()).pack(side="right")

        status = tk.Label(inner, text="감시 꺼짐", bg=PANEL, fg=DIM, font=FONT_S, anchor="w")
        status.pack(fill="x", pady=(4, 0))
        self.meter[kind] = (meter, status)

    def show_meters(self, texts):
        for kind, (meter, status) in self.meter.items():
            if not self.mon_on:
                meter.config(text="")
                status.config(text="감시 꺼짐", fg=DIM)
            elif kind in texts:
                meter.config(text=texts[kind])
                status.config(text="감시 중", fg=GREEN)
            else:
                meter.config(text="")
                status.config(text="감시 안 함", fg=DIM)

    def pick_region(self, kind, is_bar, refresh_ok):
        if ImageGrab is None:
            self.log("Pillow가 없습니다.")
            return
        hint = "빨간/파란 게이지 막대만 드래그하세요" if is_bar else "어두워지는 영역을 드래그하세요"
        self.root.withdraw()

        def done(box):
            def finish():
                self.root.deiconify()
                if box is None:
                    return
                r = self.cfg["rules"][kind]
                try:
                    img = grab(box)
                    r["region"] = list(box)
                    if is_bar:
                        pct = bar_ratio_by_color(img, kind, invert=bool(r.get("invert", False))) * 100
                        self.log(f"{kind} 막대 지정: {tuple(box)} (현재 {pct:.0f}%)")
                    else:
                        d, t = dark_stats(img)
                        self.log(f"그림 칸 지정: {tuple(box)} (검정 {d * 100 / t:.0f}%)")
                except Exception as e:
                    self.log(f"영역 지정 실패: {e}")
                refresh_ok()
            self.root.after(300, finish)

        RegionPicker(self.root, done, hint)


def enable_dpi_awareness():
    if not IS_WIN:
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def main():
    enable_dpi_awareness()
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
