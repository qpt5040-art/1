"""
손목 보호 도우미 (Windows)

설치:  pip install pynput pillow
실행:  python wrist_helper.py

[기능]
- 넘락: '거는 키'를 누르면 걸 키(넘패드)들을 넘락으로 걸고, '푸는 키'를 누르면 풀어줍니다.
- 버프: 정해진 초마다 키를 눌러줍니다. (켜고 끄는 키 / 켤 때 바로 실행)
- 소환: 소환 키를 누르면 [마법 키 -> 이름 입력 -> Enter]를 지정한 마리 수만큼 실행하고, 끝나면 넘락을 다시 겁니다.
- 체력·마력: 화면의 막대(체력/마력)와 어두워짐(시력)을 읽어서, 기준 아래/이상이면 지정한 키를 누릅니다.
- 동행자 소환 + 전체마법: 실행 키(기본 Delete) 한 번으로 스킬들을 위에서부터 차례로 누릅니다.
  (스킬 이름/키/앞 키(Shift+Z)/딜레이를 모두 직접 고칠 수 있음)
- 화면 키패드: 마우스로 누르는 넘패드 (넘패드가 없는 키보드용).
- 전체 켜기/끄기 단축키, 게임 창에서만 동작, 로그, 설정 자동 저장.

[안전장치]
- 자동으로 누르는 키(버프/체력/마력/시력)는 '게임 창이 맨 앞일 때만' 보냅니다.
  (게임 창을 먼저 골라야 동작합니다)
- 이 프로그램이 직접 보낸 키 입력은 단축키로 다시 인식하지 않습니다.
"""

import base64
import copy
import ctypes
import datetime
import io
import json
import os
import queue
import sys
import threading
import time
import tkinter as tk
from tkinter import messagebox

from pynput import keyboard

try:
    from PIL import Image, ImageGrab
except Exception:  # Pillow가 없으면 화면을 읽는 기능(체력/마력 감시, 경험치 미터기)만 꺼집니다
    Image = None
    ImageGrab = None

IS_WIN = sys.platform == "win32"
APP_NAME = "WristHelper"

# ---------------------------------------------------------------------
#  색상 / 글꼴
# ---------------------------------------------------------------------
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


# ---------------------------------------------------------------------
#  키 테이블 (vk -> 이름 / 스캔코드 / 확장키 여부)
# ---------------------------------------------------------------------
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
_k(0xBD, "-", 0x0C)
_k(0xBB, "=", 0x0D)
_k(0xDB, "[", 0x1A)
_k(0xDD, "]", 0x1B)
_k(0xDC, "₩", 0x2B)
_k(0xBA, ";", 0x27)
_k(0xDE, "'", 0x28)
_k(0xBC, ",", 0x33)
_k(0xBE, ".", 0x34)
_k(0xBF, "/", 0x35)
_k(0xC0, "`", 0x29)
for _i, _sc in enumerate([0x3B, 0x3C, 0x3D, 0x3E, 0x3F, 0x40, 0x41, 0x42, 0x43, 0x44, 0x57, 0x58]):
    _k(0x70 + _i, f"F{_i + 1}", _sc)
_k(0xA0, "왼쪽 Shift", 0x2A)
_k(0xA1, "오른쪽 Shift", 0x36)
_k(0xA2, "왼쪽 Ctrl", 0x1D)
_k(0xA3, "오른쪽 Ctrl", 0x1D, True)
_k(0xA4, "왼쪽 Alt", 0x38)
_k(0xA5, "오른쪽 Alt", 0x38, True)

VK_NUMLOCK = 0x90
NUMPAD_VKS = set(range(0x60, 0x70))
GENERIC_MODS = {0x10, 0x11, 0x12}
MOD_VKS = {0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5, 0x5B, 0x5C} | GENERIC_MODS
MOD_CHOICES = [(0, "수식키 없음"), (0xA2, "왼쪽 Ctrl +"), (0xA3, "오른쪽 Ctrl +"),
               (0xA0, "왼쪽 Shift +"), (0xA4, "왼쪽 Alt +")]


def key_name(vk):
    return KEYS.get(vk, {}).get("name") or f"VK{vk:02X}"


def fmt_binding(b):
    if not b:
        return ""
    return " + ".join([key_name(m) for m in b.get("mods", [])] + [key_name(b["vk"])])


_SHORT = {0xA0: "Shift", 0xA1: "RShift", 0xA2: "Ctrl", 0xA3: "RCtrl", 0xA4: "Alt", 0xA5: "RAlt"}


def short_binding(b):
    """Shift+Z 처럼 짧게 표시"""
    if not b:
        return ""
    return "+".join([_SHORT.get(m, key_name(m)) for m in b.get("mods", [])]
                    + [_SHORT.get(b["vk"], key_name(b["vk"]))])


def key_to_vk(key):
    vk = getattr(key, "vk", None)
    if vk is None:
        vk = getattr(getattr(key, "value", None), "vk", None)
    return vk


# ---------------------------------------------------------------------
#  Windows 키 입력 (SendInput, 스캔코드 방식 = 실제 키보드와 같은 방식)
# ---------------------------------------------------------------------
KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004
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
    """키 하나를 누르거나(up=False) 뗍니다."""
    if not IS_WIN:
        return False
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
            return _send(0, info["scan"], flags)
        return _send(vk, 0, KEYEVENTF_KEYUP if up else 0)
    except Exception:
        return False


def force_up(vk):
    """게임에 '눌린 채'로 남아 있을 수 있는 키를 확실히 뗍니다. (스캔코드 + 가상키)"""
    key_event(vk, True)
    if IS_WIN and vk != VK_NUMLOCK:
        try:
            _send(vk, 0, KEYEVENTF_KEYUP)
        except Exception:
            pass


def type_char(ch):
    """글자 하나를 유니코드 방식으로 입력합니다. (한글 이름 입력용)"""
    if not IS_WIN:
        return
    try:
        _send(0, ord(ch), KEYEVENTF_UNICODE)
        _send(0, ord(ch), KEYEVENTF_UNICODE | KEYEVENTF_KEYUP)
    except Exception:
        pass


def send_binding(b, hold=0.03, lead=0.05):
    """(수식키 + 키) 조합을 한 번 누릅니다. 수식키를 먼저 누르고 잠깐 뒤 키를 누릅니다."""
    if not b:
        return
    mods = [m for m in b.get("mods", []) if m not in GENERIC_MODS]
    for m in mods:
        key_event(m, False)
    if mods:
        time.sleep(lead)
    key_event(b["vk"], False)
    time.sleep(hold)
    key_event(b["vk"], True)
    if mods:
        time.sleep(0.03)
    for m in reversed(mods):
        key_event(m, True)


def rule_binding(r):
    """체력/마력/시력 규칙에서 '수식키 + 키' 조합"""
    if not r.get("vk"):
        return None
    return {"vk": r["vk"], "mods": [r["mod"]] if r.get("mod") else []}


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


# ---------------------------------------------------------------------
#  창 목록 / 게임 창 확인 / 창 껐다 켜기
# ---------------------------------------------------------------------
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
        u.IsIconic.argtypes = [ctypes.c_void_p]
        u.ShowWindow.argtypes = [ctypes.c_void_p, ctypes.c_int]
        u.BringWindowToTop.argtypes = [ctypes.c_void_p]
        u.SetForegroundWindow.argtypes = [ctypes.c_void_p]
        u.SetFocus.argtypes = [ctypes.c_void_p]
        u.SetFocus.restype = ctypes.c_void_p
        u.GetWindowThreadProcessId.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        u.AttachThreadInput.argtypes = [ctypes.c_ulong, ctypes.c_ulong, ctypes.c_bool]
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
    """보이는 창들의 [(hwnd, 제목)]"""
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
    """알트탭으로 바탕화면에 나갔다 오는 것과 비슷한 효과 (게임이 눌린 키 상태를 초기화)"""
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
        focus_game(title, 0.6)              # 앞으로 + 키보드 입력 포커스까지 확실히
        return True
    except Exception:
        return False


def focus_game(title, timeout=1.0):
    """게임 창을 맨 앞으로 가져오고 키보드 입력 포커스까지 맞춥니다. (클릭 없이)"""
    if not IS_WIN or not title:
        return False
    try:
        u = _u32()
        k = ctypes.windll.kernel32
        hwnd = find_hwnd(title)
        if not hwnd:
            return False
        if u.IsIconic(hwnd):
            u.ShowWindow(hwnd, 9)                      # 최소화돼 있으면 복원
        fg = u.GetForegroundWindow()
        cur = k.GetCurrentThreadId()
        fg_t = u.GetWindowThreadProcessId(fg, None) if fg else 0
        gm_t = u.GetWindowThreadProcessId(hwnd, None)
        attached = []
        for t in {fg_t, gm_t}:                         # 앞 창/게임 창의 입력 큐에 잠깐 붙어서 포커스 이동 허용
            if t and t != cur and u.AttachThreadInput(cur, t, True):
                attached.append(t)
        try:
            u.BringWindowToTop(hwnd)
            u.SetForegroundWindow(hwnd)
            u.SetFocus(hwnd)
        finally:
            for t in attached:
                u.AttachThreadInput(cur, t, False)
        end = time.time() + timeout
        while time.time() < end:
            if game_focused(title):
                return True
            time.sleep(0.05)
        return game_focused(title)
    except Exception:
        return False


# ---------------------------------------------------------------------
#  화면 읽기 (체력/마력 막대, 어두워짐)
# ---------------------------------------------------------------------
def grab(bbox):
    if ImageGrab is None:
        raise RuntimeError("Pillow(ImageGrab)가 없습니다")
    try:
        return ImageGrab.grab(bbox=tuple(bbox), all_screens=True).convert("RGB")
    except TypeError:
        return ImageGrab.grab(bbox=tuple(bbox)).convert("RGB")


def snap_encode(img):
    """가득 찼을 때 찍은 막대 사진을 글자로 저장(설정 파일에 넣기 위해)"""
    buf = io.BytesIO()
    img.convert("RGB").save(buf, "PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


def snap_decode(s):
    return Image.open(io.BytesIO(base64.b64decode(s))).convert("RGB")


def _is_text(r, g, b):
    """숫자 글자로 보이는 칸: 초록 글자, 또는 밝고 색이 거의 없는 흰색/회색 글자"""
    if g > r + 8 and g > b + 8:
        return True
    return min(r, g, b) >= 150 and max(r, g, b) - min(r, g, b) <= 60


def bar_percent(img, snap, tol=35, min_bright=80):
    """가득 찼을 때 찍어 둔 사진(snap)과 지금 모습을 세로줄별로 비교해서 막대가 얼마나 남았는지(0~100).
    막대 색이나 줄어드는 방향(왼쪽부터/오른쪽부터)과 상관없이 '찍어 둔 모습과 같은 줄'만 셉니다.
    어두운 칸(테두리·빈 칸)과 숫자 글자(초록/흰색)는 판단에 쓰지 않습니다."""
    if img.size != snap.size:
        return None
    w, h = img.size
    a, b = img.load(), snap.load()
    t2 = tol * tol
    state = []
    for x in range(w):
        valid = match = 0
        for y in range(h):
            r0, g0, b0 = b[x, y]
            if max(r0, g0, b0) < min_bright or _is_text(r0, g0, b0):
                continue
            r1, g1, b1 = a[x, y][:3]
            if _is_text(r1, g1, b1):
                continue
            valid += 1
            if (r1 - r0) ** 2 + (g1 - g0) ** 2 + (b1 - b0) ** 2 <= t2:
                match += 1
        state.append(None if valid < 2 else (match * 2 > valid))
    for x in range(w):                     # 판단할 게 없던 줄은 가까운 줄과 같게
        if state[x] is None:
            for d in range(1, w):
                for xx in (x - d, x + d):
                    if 0 <= xx < w and state[xx] is not None:
                        state[x] = state[xx]
                        break
                if state[x] is not None:
                    break
    if all(s is None for s in state):
        return None
    return sum(1 for s in state if s) * 100 / w


class RecoveryWatcher:
    """'입력이 막혔는지'를 알아채는 감시 (키를 보내거나 화면을 읽지 않고 숫자만 봅니다)
    1) 회복 키를 여러 번 눌렀는데 막대가 오르지 않으면
    2) 체력·마력 막대가 한꺼번에 거의 0%로 떨어졌다가 곧 돌아오면 (맵 이동/로딩 화면)
    -> '입력 복구가 필요하다'는 이유 글자를 돌려줍니다."""

    def __init__(self, presses=6, min_secs=2.0):
        self.presses, self.min_secs = presses, min_secs
        self.streak = {}        # 종류 -> (누른 횟수, 처음 누른 시각, 그때 %)
        self.last_pct = {}
        self.black_since = None

    def clear(self, kind):
        self.streak.pop(kind, None)

    def on_reading(self, now, vals):
        for k, v in vals.items():                       # 막대가 오르는 중이면 '잘 먹히는 것'
            prev = self.last_pct.get(k)
            if prev is not None and v > prev + 1.5:
                self.streak.pop(k, None)
            self.last_pct[k] = v
        bars = list(vals.values())
        if not bars:
            return None
        if max(bars) <= 5:                              # 막대가 전부 거의 0% (까만 화면?)
            if self.black_since is None:
                self.black_since = now
            return None
        if self.black_since is not None:
            dur = now - self.black_since
            self.black_since = None
            if 0.3 <= dur <= 25 and max(bars) >= 60:
                return f"화면이 까매졌다 돌아옴 ({dur:.0f}초) - 맵 이동으로 보임"
        return None

    def on_heal(self, kind, now, pct):
        n, t0, p0 = self.streak.get(kind, (0, now, pct))
        n += 1
        self.streak[kind] = (n, t0, p0)
        if n >= self.presses and now - t0 >= self.min_secs and pct <= p0 + 1.5:
            self.streak.pop(kind, None)
            return f"{'체력' if kind == 'hp' else '마력'} 회복 키를 {n}번 눌렀는데 막대가 오르지 않음"
        return None


def dark_stats(img, cols=16, rows=7, thr=30):
    """영역을 cols x rows 칸으로 나눠 중앙 픽셀이 거의 검정인 칸의 수 (검정 칸, 전체 칸)"""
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


# ---------------------------------------------------------------------
#  설정
# ---------------------------------------------------------------------
def app_dir():
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    folder = os.path.join(base, APP_NAME)
    os.makedirs(folder, exist_ok=True)
    return folder


def _bind(vk, mods=None):
    return {"vk": vk, "mods": list(mods or [])}


def _rule(thr, interval):
    return {"on": True, "region": None, "snap": None, "mod": 0xA2, "vk": None,
            "thr": thr, "interval": interval}


RULE_NAMES = {"hp": "체력", "mp": "마력", "shp": "소환수 체력", "smp": "소환수 마력", "dark": "시력"}

DEFAULT = {
    "game_title": "",
    "only_in_game": True,
    "topmost": False,
    "lock_trigger": _bind(0x6D),            # 키패드 -
    "unlock_trigger": _bind(0x6B),          # 키패드 +
    "lock_keys": [0x61, 0x63, 0x64, 0x67, 0x68, 0x69],
    "refocus": True,
    "step_ms": 150,
    "press_ms": 60,                         # 버프/회복 키를 누르고 있는 시간
    "lead_ms": 80,                          # Ctrl 같은 수식키를 먼저 누르고 기다리는 시간
    "lock_delays": {},                      # 걸 키별 대기(ms): {"97": 50, ...}
    "auto_recover": True,                   # 회복이 안 먹히거나 맵 이동 같으면 입력을 자동으로 다시 잡기
    "recover_refocus": True,                # 복구할 때 게임 창 껐다 켜기
    "recover_presses": 6,                   # 회복 키를 이만큼 눌러도 막대가 안 오르면 복구
    "recover_key": None,                    # 복구 단축키 (선택)
    "buff_toggle": _bind(0x6F),             # 키패드 /
    "buff_now": True,
    "buffs": [{"on": False, "key": None, "sec": 600} for _ in range(12)],
    "monitor_toggle": _bind(0x6A),          # 키패드 *
    "smonitor_toggle": None,                # 소환수 체력·마력 감시 켜고 끄는 키
    "rules": {"hp": _rule(70, 0.2), "mp": _rule(50, 1.0),
              "shp": _rule(70, 0.5), "smp": _rule(40, 1.0), "dark": _rule(80, 0.3)},
    "summon": {"magic": None, "interval": 0.1, "name": "",
               "trigger": _bind(0x6E), "count": 6, "relock": True},
    "all_on": _bind(0x2D),                  # Insert
    "all_off": _bind(0x24),                 # Home
    "all_lock": True,                       # 전체 켜기/끄기에 넘락 걸기/풀기도 포함
    "combo": {
        "on": True, "hold": 40, "relock": True,   # relock: 스킬이 다 나간 뒤 넘락 다시 걸기
        "trigger": _bind(0x2E),             # Delete
        "pre": _bind(0x5A, [0xA0]),         # Shift+Z
        "pre_delay": 100,
        "skills": [
            {"name": "파력무참", "key": _bind(0x4C), "pre": True, "delay": 300},
            {"name": "귀혼추혼소", "key": _bind(0x58), "pre": True, "delay": 300},
            {"name": "동행자 소환", "key": _bind(0x78), "pre": False, "delay": 100},
            {"name": "공력증강", "key": _bind(0x32), "pre": False, "delay": 300},
            {"name": "백호의희원첨", "key": _bind(0x44), "pre": True, "delay": 100},
            {"name": "전체마법", "key": _bind(0x77), "pre": False, "delay": 0},
        ],
    },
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
    seen, uniq = set(), []
    for vk in cfg.get("lock_keys", []):          # 같은 키가 두 번 들어 있으면 한 번만
        if vk not in seen:
            seen.add(vk)
            uniq.append(vk)
    cfg["lock_keys"] = uniq
    if not isinstance(cfg.get("lock_delays"), dict):
        cfg["lock_delays"] = {}
    skills = cfg["combo"]["skills"]
    while len(skills) < 6:
        skills.append(copy.deepcopy(DEFAULT["combo"]["skills"][len(skills)]))
    cfg["combo"]["skills"] = skills[:6]
    for k in ("exp", "glyphs", "maps", "map_region", "meter_open"):   # 없앤 경험치 미터기 설정
        cfg.pop(k, None)
    for kind, r in cfg["rules"].items():
        old = r.pop("key", None)                  # 예전 설정(키 한 칸) -> 수식키 + 키
        r.pop("ref", None)
        if old and not r.get("vk"):
            r["vk"] = old.get("vk")
            mods = old.get("mods") or []
            r["mod"] = mods[0] if mods else 0xA2        # 예전엔 수식키 없이 저장 -> Ctrl + 키패드로
        if kind != "dark" and r.get("region") and not r.get("snap"):
            r["region"] = None                    # 예전 방식으로 지정한 막대는 다시 지정해야 함
            cfg["_recal"] = True
    return cfg


# ---------------------------------------------------------------------
#  화면 영역 지정 (마우스로 드래그)
# ---------------------------------------------------------------------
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
        self.x0, self.y0 = x0, y0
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
        if box[2] - box[0] < 3 or box[3] - box[1] < 2:
            self._finish(None)
        else:
            self._finish(box)

    def _finish(self, box):
        self.destroy()
        self.on_done(box)


# ---------------------------------------------------------------------
#  키 지정 칩 (눌러서 다음에 누르는 키로 바꿈)
# ---------------------------------------------------------------------
class KeyChip(tk.Frame):
    def __init__(self, master, app, getter, setter, mods=False, numpad_only=False,
                 empty="키 지정", style="blue", clearable=False):
        super().__init__(master, bg=master["bg"])
        self.app, self.getter, self.setter = app, getter, setter
        self.mods, self.numpad_only = mods, numpad_only
        self.empty, self.style = empty, style
        self.btn = tk.Button(self, command=self.start, relief="flat", bd=0, font=FONT_B,
                             padx=10, pady=3, cursor="hand2")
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


# ---------------------------------------------------------------------
#  화면 키패드
# ---------------------------------------------------------------------
def make_noactivate(win):
    """창을 눌러도 게임 창에서 포커스를 빼앗지 않게 합니다 (화면 키패드용)"""
    if not IS_WIN:
        return
    try:
        win.update_idletasks()
        u = ctypes.windll.user32
        u.GetParent.argtypes = [ctypes.c_void_p]
        u.GetParent.restype = ctypes.c_void_p
        u.GetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int]
        u.GetWindowLongW.restype = ctypes.c_long
        u.SetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_long]
        hwnd = u.GetParent(win.winfo_id()) or win.winfo_id()
        style = u.GetWindowLongW(hwnd, -20)
        u.SetWindowLongW(hwnd, -20, style | 0x08000000 | 0x00000080)   # NOACTIVATE | TOOLWINDOW
    except Exception:
        pass


class KeypadWindow(tk.Toplevel):
    """마우스로 누르는 화면 키패드 (넘패드가 없는 키보드용). 누르고 있는 동안 키가 눌립니다."""

    LAYOUT = [  # (글자, vk, 줄, 칸, 세로칸, 가로칸)
        ("Num", 0x90, 0, 0, 1, 1), ("/", 0x6F, 0, 1, 1, 1), ("*", 0x6A, 0, 2, 1, 1),
        ("-", 0x6D, 0, 3, 1, 1),
        ("7", 0x67, 1, 0, 1, 1), ("8", 0x68, 1, 1, 1, 1), ("9", 0x69, 1, 2, 1, 1),
        ("+", 0x6B, 1, 3, 2, 1),
        ("4", 0x64, 2, 0, 1, 1), ("5", 0x65, 2, 1, 1, 1), ("6", 0x66, 2, 2, 1, 1),
        ("1", 0x61, 3, 0, 1, 1), ("2", 0x62, 3, 1, 1, 1), ("3", 0x63, 3, 2, 1, 1),
        ("0", 0x60, 4, 0, 1, 2), (".", 0x6E, 4, 2, 1, 1),
    ]

    def __init__(self, master):
        super().__init__(master)
        self.title("키패드")
        self.configure(bg=BG)
        try:
            self.attributes("-topmost", True)
        except tk.TclError:
            pass
        self.resizable(False, False)
        for text, vk, r, c, rs, cs in self.LAYOUT:
            b = tk.Button(self, text=text, font=FONT_B, bg=CARD, fg=FG, activebackground=BLUE,
                          activeforeground="#04142b", relief="flat", bd=0, width=4, cursor="hand2")
            b.grid(row=r, column=c, rowspan=rs, columnspan=cs, sticky="nsew", padx=3, pady=3,
                   ipady=10)
            b.bind("<ButtonPress-1>", lambda e, v=vk: self._down(v))
            b.bind("<ButtonRelease-1>", lambda e, v=vk: self._up(v))
        tk.Label(self, text="누르고 있는 동안 키가 눌립니다 (Num = 넘락 한 번)", bg=BG, fg=DIM,
                 font=FONT_S).grid(row=5, column=0, columnspan=4, pady=(2, 8))
        make_noactivate(self)

    def _down(self, vk):
        if vk != VK_NUMLOCK:
            key_event(vk, False)

    def _up(self, vk):
        if vk == VK_NUMLOCK:
            numlock_tap()
        else:
            key_event(vk, True)


# ---------------------------------------------------------------------
#  메인 앱
# ---------------------------------------------------------------------
class App:
    def __init__(self, root):
        self.root = root
        root.title("손목 보호 도우미")
        root.configure(bg=BG)
        self.cfg = load_cfg()

        self.pressed = set()
        self.capture_req = None
        self.busy = threading.Lock()
        self.input_lock = threading.RLock()      # 키 입력이 서로 섞이지 않게 한 번에 하나씩
        self.q = queue.Queue()
        self.log_lock = threading.Lock()
        self.log_text = None
        self.locked = False
        self.buff_on = False
        self.mon_on = False
        self.buff_thread = None
        self.mon_thread = None
        self.smon_on = False
        self.smon_thread = None
        self.chips = []
        self.meter = {}
        self._warned_game = 0.0
        self._last_heal_log = {}
        self._warned_focus = 0.0
        self._last_recover = 0.0
        self._recover_gap = 10.0
        self._warned_hotkey = 0.0
        self.alive = True
        self.collapsed = False
        self.keypad = None
        self._snap_cache = {}
        self.pre_btns = []
        self.pre_delay_label = None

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
            self.log("먼저 '창 고르기'로 게임 창을 골라 주세요. (자동 키 입력은 게임 창이 앞일 때만 동작합니다)")
        if self.cfg.pop("_recal", False):
            self.log("체력/마력 막대 인식 방식이 바뀌었어요. 가득 찼을 때 '막대 지정'을 다시 해 주세요.")

    # ------------------------------------------------------------ 공통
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
        self.root.after(30000, self._autosave)

    def _on_close(self):
        self.alive = False
        self.buff_on = False
        self.mon_on = False
        self.smon_on = False
        self.save()
        try:
            self.listener.stop()
        except Exception:
            pass
        self.root.destroy()

    # ------------------------------------------------------------ 게임 창 / 권한
    def hotkeys_allowed(self):
        if not self.cfg["only_in_game"] or not self.cfg["game_title"]:
            return True
        return game_focused(self.cfg["game_title"])

    def can_auto_send(self):
        """자동 입력은 게임 창을 골랐고, 그 창이 맨 앞일 때만"""
        title = self.cfg["game_title"]
        if not title:
            if time.time() - self._warned_game > 10:
                self._warned_game = time.time()
                self.log("게임 창을 먼저 골라 주세요. (고르기 전에는 자동 입력을 보내지 않습니다)")
            return False
        if game_focused(title):
            return True
        if time.time() - self._warned_focus > 15:
            self._warned_focus = time.time()
            self.log(f"게임 창이 맨 앞이 아니라서 자동 입력을 건너뜁니다. (지금 앞 창: '{foreground_title() or '없음'}' / "
                     f"고른 게임 창: '{title}')")
        return False

    def run_async(self, fn, *a):
        def worker():
            if not self.busy.acquire(blocking=False):
                self.log("지금 다른 동작을 실행 중이라 이번 입력은 무시했습니다. 잠시 뒤 다시 눌러 주세요.")
                return
            try:
                with self.input_lock:
                    fn(*a)
            except Exception as e:
                self.log(f"오류: {e}")
            finally:
                self.busy.release()
        threading.Thread(target=worker, daemon=True).start()

    # ------------------------------------------------------------ 키보드 리스너
    def _win_filter(self, msg, data):
        # 이 프로그램(또는 다른 프로그램)이 보낸 가짜 키 입력은 단축키로 처리하지 않음
        return not (data.flags & 0x10)

    def begin_capture(self, done, cancel, mods, numpad_only):
        old = self.capture_req
        if old:
            self.ui(old["cancel"])
        self.capture_req = {"done": done, "cancel": cancel, "mods": mods,
                            "numpad_only": numpad_only}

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
                self.log("넘패드 키를 눌러 주세요. (NumLock이 켜진 상태에서)")
                return
            mods = []
            if cap["mods"]:
                mods = sorted(v for v in self.pressed if v in MOD_VKS and v not in GENERIC_MODS)
            self.capture_req = None
            self.ui(cap["done"], {"vk": vk, "mods": mods})
            return

        self._handle_hotkeys(vk)

    def _on_release(self, key):
        vk = key_to_vk(key)
        if vk is not None:
            self.pressed.discard(vk)

    def _match(self, b, vk):
        return bool(b) and b["vk"] == vk and set(b.get("mods", [])) <= self.pressed

    def _handle_hotkeys(self, vk):
        c = self.cfg
        table = [
            (c["lock_trigger"], lambda: self.run_async(self.act_lock)),
            (c["unlock_trigger"], lambda: self.run_async(self.act_unlock)),
            (c["summon"]["trigger"], lambda: self.run_async(self.act_summon)),
            (c["combo"]["trigger"] if c["combo"]["on"] else None,
             lambda: self.run_async(self.act_combo)),
            (c["buff_toggle"], lambda: self.ui(self.toggle_buff)),
            (c["monitor_toggle"], lambda: self.ui(self.toggle_monitor)),
            (c.get("smonitor_toggle"), lambda: self.ui(self.toggle_summon_monitor)),
            (c["all_on"], lambda: self.ui(self.all_on)),
            (c["all_off"], lambda: self.ui(self.all_off)),
            (c.get("recover_key"), lambda: self.run_async(self.act_recover)),
        ]
        for b, fn in table:
            if self._match(b, vk):
                if not self.hotkeys_allowed():
                    if time.time() - self._warned_hotkey > 5:
                        self._warned_hotkey = time.time()
                        self.log(f"단축키({fmt_binding(b)})를 눌렀지만 게임 창이 맨 앞이 아니라서 무시했습니다. "
                                 f"(지금 앞 창: '{foreground_title() or '없음'}') "
                                 "맨 위 '단축키: 게임 창에서만'을 눌러 '어디서나'로 바꾸면 어느 창에서든 동작해요.")
                    return
                fn()
                return

    # ------------------------------------------------------------ 동작: 넘락 / 소환
    def act_lock(self, refocus=None, clean=True, keys=None, quiet=False, fast=False):
        """refocus: None이면 설정값 사용 / clean: 걸기 전에 눌림 상태를 먼저 풀지 여부
        (소환 뒤 빠르게 다시 걸 때는 clean=False로 걸린 키가 끊기지 않게 함)
        keys: 일부 키만 다시 걸 때 / quiet: 로그 생략 / fast: 단계 대기를 짧게"""
        keys = list(self.cfg["lock_keys"]) if keys is None else list(keys)
        if not keys:
            self.log("걸 키가 없습니다. '+ 키 추가'로 넘패드 키를 넣어 주세요.")
            return
        step = max(0.03, self.cfg["step_ms"] / 1000)
        if fast:
            step = min(step, 0.05)

        def wait_for(vk):                   # 키마다 정한 대기(ms)가 있으면 그것을, 없으면 단계 대기를 씀
            w = self.lock_wait(vk, step)
            return min(w, 0.05) if fast else w

        refocused = False
        if self.cfg["refocus"] if refocus is None else refocus:
            refocused = refocus_game(self.cfg["game_title"])
            time.sleep(step)
        if not numlock_is_on():
            numlock_tap()
            time.sleep(step)
        if clean:
            for vk in keys:             # 남아 있을지 모르는 눌림 상태 정리
                force_up(vk)
            time.sleep(step)
        for vk in keys:                 # 1) 걸 키를 위에서부터 차례로 누르고
            key_event(vk, False)
            time.sleep(wait_for(vk))
        numlock_tap()                   # 2) NumLock을 꺼서
        time.sleep(step)
        for vk in keys:                 # 3) 같은 순서로 키를 뗀다 (게임은 아직 눌린 걸로 앎)
            key_event(vk, True)
            time.sleep(wait_for(vk))
        numlock_tap()                   # 4) NumLock을 다시 켬 (불 들어옴)
        time.sleep(step)
        self.locked = True
        if not quiet:
            self.log("넘락을 걸었습니다." + (" (게임 창을 한 번 껐다 켰습니다)" if refocused else ""))

    def lock_wait(self, vk, default):
        d = self.cfg["lock_delays"].get(str(vk))
        try:
            return max(0.02, int(d) / 1000) if d is not None else default
        except (TypeError, ValueError):
            return default

    def act_unlock(self, refocus=None, quiet=False):
        keys = list(self.cfg["lock_keys"])
        step = max(0.03, self.cfg["step_ms"] / 1000)
        refocused = False
        if self.cfg["refocus"] if refocus is None else refocus:
            refocused = refocus_game(self.cfg["game_title"])
            time.sleep(step)
        if not numlock_is_on():
            numlock_tap()
            time.sleep(step)
        for vk in keys:
            force_up(vk)
            time.sleep(0.02)
        self.locked = False
        if not quiet:
            self.log("넘락을 풀었습니다." + (" (게임 창을 한 번 껐다 켰습니다)" if refocused else ""))

    def act_summon(self):
        s = self.cfg["summon"]
        if not s["magic"]:
            self.log("소환: 마법 키를 먼저 지정해 주세요.")
            return
        name = s["name"]
        n = max(1, int(s["count"]))
        iv = max(0.02, float(s["interval"]))
        if self.locked:
            self.act_unlock()
        for _ in range(n):
            send_binding(s["magic"])
            time.sleep(iv)
            for ch in name:
                type_char(ch)
                time.sleep(0.02)
            time.sleep(iv)
            send_binding(_bind(0x0D))
            time.sleep(iv)
        self.log(f"소환 {n}마리 완료 ({name})")
        if s["relock"]:
            self.act_lock()

    def test_key(self, b):
        if not b:
            self.log("키를 먼저 지정해 주세요.")
            return
        self.log("2초 뒤에 키를 누릅니다. 게임 창을 앞에 두세요.")
        time.sleep(2)
        if self.can_auto_send():
            self.send_auto(b)
            self.log(f"키 시험: {fmt_binding(b)}")
        else:
            self.log("게임 창이 앞에 없어서 키를 보내지 않았습니다.")

    # ------------------------------------------------------------ 버프 / 감시 (백그라운드)
    def toggle_buff(self):
        self.buff_on = not self.buff_on
        if self.buff_on:
            if not (self.buff_thread and self.buff_thread.is_alive()):
                self.buff_thread = threading.Thread(target=self.buff_loop, daemon=True)
                self.buff_thread.start()
            self.log("버프를 켰습니다.")
        else:
            self.log("버프를 껐습니다.")
        self.refresh_run_state()

    def toggle_monitor(self):
        self.mon_on = not self.mon_on
        if self.mon_on:
            if ImageGrab is None:
                self.log("Pillow가 없어서 감시를 켤 수 없습니다.")
                self.mon_on = False
            elif not any(self.cfg["rules"][k]["on"] and self.cfg["rules"][k]["region"]
                         for k in ("hp", "mp", "dark")):
                self.log("지정된 감시 영역이 없습니다. '막대 지정'을 먼저 해 주세요.")
                self.mon_on = False
            else:
                if not (self.mon_thread and self.mon_thread.is_alive()):
                    self.mon_thread = threading.Thread(target=self.monitor_loop, daemon=True)
                    self.mon_thread.start()
                self.log("본캐 체력·마력 감시를 켰습니다.")
        else:
            self.log("본캐 체력·마력 감시를 껐습니다.")
        self.refresh_run_state()

    def toggle_summon_monitor(self):
        self.smon_on = not self.smon_on
        if self.smon_on:
            rules = self.cfg["rules"]
            if ImageGrab is None:
                self.log("Pillow가 없어서 감시를 켤 수 없습니다.")
                self.smon_on = False
            elif not any(rules[k]["on"] and rules[k]["region"] for k in ("shp", "smp")):
                self.log("소환수 막대 영역이 없습니다. 소환수 정보창의 체력·마력 막대를 '막대 지정'해 주세요.")
                self.smon_on = False
            else:
                if not (self.smon_thread and self.smon_thread.is_alive()):
                    self.smon_thread = threading.Thread(target=self.monitor_loop, args=("summon",),
                                                        daemon=True)
                    self.smon_thread.start()
                self.log("소환수 체력·마력 감시를 켰습니다.")
        else:
            self.log("소환수 체력·마력 감시를 껐습니다.")
        self.refresh_run_state()

    def all_on(self):
        self.log("전체 켜기를 시작합니다…")
        self.run_async(self.act_all_on)

    def act_all_on(self):
        """넘락 걸기 -> (게임 창 앞으로) -> 버프 켜기 -> 체력·마력 감시 켜기 (차례로)"""
        title = self.cfg["game_title"]
        if not title:
            self.log("⚠ 게임 창을 고르지 않았어요. '창 고르기'를 먼저 해야 버프·회복이 동작합니다.")
        if self.cfg["all_lock"]:
            self.act_lock()
        if title and not game_focused(title):       # 버튼으로 눌렀거나 창이 바뀐 경우: 게임 창을 앞으로
            ok = focus_game(title, 1.0)
            self.log("게임 창을 맨 앞으로 가져왔습니다." if ok else
                     "게임 창을 맨 앞으로 가져오지 못했어요. 게임 창을 한 번 클릭해 주세요.")
        self.check_conflicts()
        self.ui(self._start_auto)
        self.log("전체 켜기" + (": 넘락 → 버프 → 본캐 체력·마력 → 소환수 체력·마력" if self.cfg["all_lock"]
                              else ": 버프 → 본캐 체력·마력 → 소환수 체력·마력"))

    def recover_input(self, why, force=False):
        """게임이 키 입력을 못 받는 상태일 때: 게임 창을 다시 활성화하고 걸린 키를 다시 건다.
        (전체 켜기를 한 번 더 누르는 것과 비슷한 효과를 자동으로)"""
        now = time.time()
        title = self.cfg["game_title"]
        if not title:
            return
        if not force and (now - self._last_recover < self._recover_gap or not game_focused(title)):
            return
        recent = (now - self._last_recover) < 90        # 복구해도 계속 안 되면 간격을 점점 늘림 (창이 계속 깜빡이지 않게)
        self._recover_gap = min(self._recover_gap * 2, 120.0) if recent else 10.0
        self._last_recover = now
        self.log(f"입력이 막힌 것 같아 다시 잡습니다 — {why}" +
                 (" (연속 복구: 회복 아이템/키 설정도 확인해 보세요)" if recent else ""))
        with self.input_lock:
            if self.cfg["recover_refocus"]:
                refocus_game(title)
            elif not game_focused(title):
                focus_game(title, 1.0)
            if self.locked:
                self.act_lock(refocus=False, clean=True, quiet=True)
        self.log("입력 복구를 마쳤습니다.")

    def act_recover(self):
        self.recover_input("직접 누름", force=True)

    def send_auto(self, b):
        """버프/회복 키를 누름. 누른 키가 '걸 키'와 같으면 떼는 순간 걸림이 풀리므로 그 키만 바로 다시 겁니다."""
        with self.input_lock:
            send_binding(b, hold=max(0.01, self.cfg["press_ms"] / 1000),
                         lead=max(0.0, self.cfg["lead_ms"] / 1000))
            if b and self.locked and b["vk"] in self.cfg["lock_keys"]:
                self.act_lock(refocus=False, clean=False, keys=[b["vk"]], quiet=True, fast=True)

    def check_conflicts(self):
        lock = set(self.cfg["lock_keys"])
        hits = []
        for i, row in enumerate(self.cfg["buffs"]):
            if row["on"] and row["key"] and row["key"]["vk"] in lock:
                hits.append(f"버프 {i + 1}줄({key_name(row['key']['vk'])})")
        for kind, name in RULE_NAMES.items():
            r = self.cfg["rules"][kind]
            b = rule_binding(r)
            if r["on"] and b and b["vk"] in lock:
                hits.append(f"{name} 회복({key_name(b['vk'])})")
        if hits:
            self.log("⚠ 걸 키와 겹치는 키: " + ", ".join(hits) +
                     " — 누를 때마다 그 키의 걸림이 풀려서, 누른 뒤 자동으로 다시 걸어 줍니다. "
                     "가능하면 걸 키와 다른 키로 바꾸세요.")
        return hits

    def _start_auto(self):
        if not self.buff_on:
            self.toggle_buff()
        if not self.mon_on:
            self.toggle_monitor()
        rules = self.cfg["rules"]
        if not self.smon_on and any(rules[k]["on"] and rules[k]["region"] for k in ("shp", "smp")):
            self.toggle_summon_monitor()

    def all_off(self):
        if self.buff_on:
            self.toggle_buff()
        if self.mon_on:
            self.toggle_monitor()
        if self.smon_on:
            self.toggle_summon_monitor()
        if self.cfg["all_lock"]:
            self.run_async(self.act_unlock)

    def buff_loop(self):
        due = {}
        while self.buff_on:
            now = time.time()
            for i, row in enumerate(self.cfg["buffs"]):
                if row["on"] and row["key"] and i not in due:
                    due[i] = now if self.cfg["buff_now"] else now + max(1, row["sec"])
            for i in sorted(due):
                row = self.cfg["buffs"][i]
                if not (row["on"] and row["key"]):
                    due.pop(i, None)
                    continue
                if time.time() >= due[i]:
                    if self.busy.locked() or not self.can_auto_send():
                        due[i] = time.time() + 1
                        continue
                    self.send_auto(row["key"])
                    due[i] = time.time() + max(1, float(row["sec"]))
                    time.sleep(0.15)
            time.sleep(0.2)

    def monitor_loop(self, group="main"):
        """group='main': 본캐 마력·체력·시력 / group='summon': 소환수 마력·체력 (각자 따로 켜고 끔)"""
        kinds = self.MON_GROUPS[group]
        is_on = (lambda: self.mon_on) if group == "main" else (lambda: self.smon_on)
        last = {k: 0.0 for k in kinds}
        last_ui = 0.0
        watch = (RecoveryWatcher(presses=max(2, int(self.cfg.get("recover_presses", 6))))
                 if group == "main" else None)
        while is_on():
            texts, hits, vals = {}, [], {}
            present = None                      # 소환수가 나와 있는지 (소환수 체력이 3% 이상이면 있음)
            for kind in kinds:                  # 마력 -> 체력 -> (시력) 순
                r = self.cfg["rules"][kind]
                if not (r["on"] and r["region"]):
                    continue
                try:
                    img = grab(r["region"])
                    if kind == "dark":
                        d, t = dark_stats(img)
                        texts[kind] = f"검정 {d}/{t}"
                        hit = d * 100 / t > r["thr"]
                    else:
                        snap = self.get_snap(kind, r)
                        pct = bar_percent(img, snap) if snap is not None else None
                        if pct is None:
                            texts[kind] = "다시 지정 필요"
                            continue
                        texts[kind] = f"{pct:.0f}%"
                        vals[kind] = pct
                        hit = pct < r["thr"]
                        if kind == "shp":
                            present = pct >= 3
                except Exception:
                    texts[kind] = "캡처 실패"
                    continue
                if not hit and watch is not None:
                    watch.clear(kind)
                if hit and rule_binding(r) and time.time() - last[kind] >= float(r["interval"]):
                    hits.append(kind)
            if group == "summon" and present is False:      # 소환수가 없거나 쓰러졌으면 누르지 않음
                hits = []
                for k in ("shp", "smp"):
                    if k in texts:
                        texts[k] = "소환수 없음"
            auto = self.cfg.get("auto_recover", True) and watch is not None
            if auto:
                why = watch.on_reading(time.time(), vals)
                if why:
                    self.recover_input(why)
            for kind in hits:
                if self.busy.locked() or not self.can_auto_send():
                    break
                r = self.cfg["rules"][kind]
                self.send_auto(rule_binding(r))
                last[kind] = time.time()
                if time.time() - self._last_heal_log.get(kind, 0) > 3:
                    self._last_heal_log[kind] = time.time()
                    self.log(f"{RULE_NAMES[kind]} 회복 키를 눌렀습니다 ({texts.get(kind, '')})")
                if auto and kind in vals:
                    why = watch.on_heal(kind, time.time(), vals[kind])
                    if why:
                        self.recover_input(why)
                        break
            if time.time() - last_ui > 0.3:
                last_ui = time.time()
                self.ui(self.show_meters, texts, group)
            time.sleep(0.1)
        self.ui(self.show_meters, {}, group)

    # ------------------------------------------------------------ UI 부품
    def card(self, parent, title, hint="", title_fg=FG):
        outer = tk.Frame(parent, bg=BG)
        head = tk.Frame(outer, bg=BG)
        head.pack(fill="x")
        tk.Label(head, text=title, bg=BG, fg=title_fg, font=FONT_B).pack(side="left")
        if hint:
            tk.Label(head, text=hint, bg=BG, fg=DIM, font=FONT_S).pack(side="right")
        body = tk.Frame(outer, bg=PANEL, padx=10, pady=8)
        body.pack(fill="x", pady=(3, 0))
        return outer, body

    def button(self, parent, text, cmd, bg=CARD, fg=FG, **kw):
        return tk.Button(parent, text=text, command=cmd, bg=bg, fg=fg, activebackground=bg,
                         activeforeground=fg, relief="flat", bd=0, font=FONT_B, padx=10,
                         pady=4, cursor="hand2", **kw)

    def toggle(self, parent, getter, setter, on="켬", off="끔"):
        b = tk.Button(parent, relief="flat", bd=0, font=FONT_B, width=4, cursor="hand2")

        def refresh():
            v = getter()
            b.config(text=on if v else off, bg=GREEN if v else CARD,
                     fg="#08210f" if v else DIM,
                     activebackground=GREEN if v else CARD)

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

    def label(self, parent, text, fg=DIM, font=FONT, **kw):
        return tk.Label(parent, text=text, bg=parent["bg"], fg=fg, font=font, **kw)

    def setter_for(self, d, key):
        return lambda v: d.__setitem__(key, v)

    # ------------------------------------------------------------ UI 구성
    def _build_ui(self):
        c = self.cfg
        root = self.root

        # ---- 머리글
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
        self.keypad_btn = self.button(head, "키패드 열기", self.open_keypad)
        self.keypad_btn.pack(side="right", padx=4)

        # ---- 본문 (3열)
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

        # ---- 아래 실행 줄
        self.bottom = tk.Frame(root, bg=BG)
        self.bottom.pack(fill="x", padx=14, pady=(10, 12))
        self.button(self.bottom, "지금 실행 (넘락 걸기)",
                    lambda: self.run_async(self.act_lock), bg=YELLOW, fg="#2b1d00"
                    ).pack(side="left", fill="x", expand=True, ipady=8, padx=(0, 8))
        self.button(self.bottom, "전체 켜기", self.all_on, bg=GREEN, fg="#08210f"
                    ).pack(side="left", ipady=8, padx=2)
        self.chip(self.bottom, lambda: c["all_on"], self.setter_for(c, "all_on"),
                  style="dark", empty="키 지정", clearable=True).pack(side="left", padx=(2, 10))
        self.button(self.bottom, "전체 끄기", self.all_off, bg=RED, fg="#ffffff"
                    ).pack(side="left", ipady=8, padx=2)
        self.chip(self.bottom, lambda: c["all_off"], self.setter_for(c, "all_off"),
                  style="dark", empty="키 지정", clearable=True).pack(side="left", padx=2)
        self.label(self.bottom, "넘락 포함").pack(side="left", padx=(14, 4))
        self.toggle(self.bottom, lambda: c["all_lock"], self.setter_for(c, "all_lock")
                    ).pack(side="left")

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
        on = self.buff_on or self.mon_on or self.smon_on
        parts = []
        if self.buff_on:
            parts.append("버프")
        if self.mon_on:
            parts.append("본캐")
        if self.smon_on:
            parts.append("소환수")
        self.state_dot.config(text=("작동 중 (" + "·".join(parts) + ") ●") if on else "대기 중 ●",
                              fg=GREEN if on else DIM)
        self.buff_run_btn.config(
            text="버프 끄기  (지금 켜져 있음)" if self.buff_on else "버프 켜기  (지금 꺼져 있음)",
            bg=GREEN if self.buff_on else CARD, fg="#08210f" if self.buff_on else FG,
            activebackground=GREEN if self.buff_on else CARD)
        self.mon_run_btn.config(
            text="감시 끄기  (지금 켜져 있음)" if self.mon_on else "감시 켜기  (지금 꺼져 있음)",
            bg=GREEN if self.mon_on else CARD, fg="#08210f" if self.mon_on else FG,
            activebackground=GREEN if self.mon_on else CARD)
        self.smon_run_btn.config(
            text="소환수 감시 끄기  (지금 켜져 있음)" if self.smon_on else "소환수 감시 켜기  (지금 꺼져 있음)",
            bg=GREEN if self.smon_on else CARD, fg="#08210f" if self.smon_on else FG,
            activebackground=GREEN if self.smon_on else CARD)

    # ------------------------------------------------------------ 키패드 / 막대 읽기
    def open_keypad(self):
        if self.keypad is not None:
            try:
                if self.keypad.winfo_exists():
                    self.keypad.lift()
                    return
            except Exception:
                pass
        self.keypad = KeypadWindow(self.root)

    def get_snap(self, kind, r):
        src = r.get("snap")
        if not src:
            return None
        hit = self._snap_cache.get(kind)
        if hit is None or hit[0] != src:
            hit = (src, snap_decode(src))
            self._snap_cache[kind] = hit
        return hit[1]

    def read_now(self, kind):
        r = self.cfg["rules"][kind]
        name = RULE_NAMES[kind]
        if not r["region"]:
            self.log("먼저 영역을 지정해 주세요.")
            return
        self.root.withdraw()

        def go():
            try:
                img = grab(r["region"])
                if kind == "dark":
                    d, t = dark_stats(img)
                    msg = f"검정 {d}/{t}"
                else:
                    snap = self.get_snap(kind, r)
                    pct = bar_percent(img, snap) if snap is not None else None
                    msg = "다시 지정 필요" if pct is None else f"{pct:.0f}%"
                self.log(f"{name} 지금 읽은 값: {msg}")
            except Exception as e:
                self.log(f"읽기 실패: {e}")
            self.root.deiconify()

        self.root.after(300, go)

    def mod_button(self, parent, d, key="mod"):
        """누를 때마다 수식키(없음 → Ctrl → Shift → Alt …)가 바뀌는 버튼"""
        names = dict(MOD_CHOICES)
        b = tk.Button(parent, relief="flat", bd=0, font=FONT_B, padx=8, pady=3,
                      cursor="hand2", bg=CARD, fg=FG, activebackground=CARD)

        def click():
            vals = [v for v, _ in MOD_CHOICES]
            cur = d.get(key, 0)
            i = vals.index(cur) if cur in vals else 0
            d[key] = vals[(i + 1) % len(vals)]
            b.config(text=names[d[key]])

        b.config(text=names.get(d.get(key, 0), "수식키 없음"), command=click)
        return b

    # ------------------------------------------------------------ 동행자 소환 + 전체마법
    def act_combo(self):
        c = self.cfg["combo"]
        if not c["on"]:
            return
        hold = max(0.005, float(c["hold"]) / 1000)
        skills = c["skills"]
        done = []
        was_locked = bool(c.get("relock", True) and self.locked)
        if was_locked:                      # 걸린 키(예: 1번)가 스킬 도중에 눌리지 않게 먼저 풀고 시작
            self.act_unlock(refocus=False, quiet=True)
        for i, sk in enumerate(skills):
            if not sk["key"]:
                continue
            if sk["pre"] and c["pre"]:
                send_binding(c["pre"], hold=hold)
                time.sleep(max(0, int(c["pre_delay"])) / 1000)
            send_binding(sk["key"], hold=hold)
            done.append(sk["name"])
            if i < len(skills) - 1:
                time.sleep(max(0, int(sk["delay"])) / 1000)
        self.log("실행: " + " → ".join(done) if done else "실행할 스킬 키가 없습니다.")
        if was_locked:
            self.act_lock(refocus=False, clean=False)      # 스킬이 다 나간 뒤 다시 걸기

    def refresh_pre_buttons(self):
        c = self.cfg["combo"]
        for btn, sk in self.pre_btns:
            on = bool(sk["pre"] and c["pre"])
            btn.config(text=short_binding(c["pre"]) if on else "—", fg=BLUE if on else DIM)
        if self.pre_delay_label is not None:
            self.pre_delay_label.config(text=(short_binding(c["pre"]) or "앞 키") + " 후")

    def _build_combo(self, parent):
        c = self.cfg["combo"]
        outer, body = self.card(parent, "동행자 소환 + 전체마법",
                                "실행 키를 누르면 위에서부터 차례로", title_fg=YELLOW)
        outer.pack(fill="x", pady=(10, 0))
        self.pre_btns = []
        self.pre_delay_label = None

        r = tk.Frame(body, bg=PANEL)
        r.pack(fill="x", pady=(0, 6))
        self.toggle(r, lambda: c["on"], self.setter_for(c, "on"), on="사용", off="사용 안 함"
                    ).pack(side="left")
        self.label(r, "누름 유지").pack(side="left", padx=(12, 4))
        self.entry(r, c, "hold", int, 5).pack(side="left")
        self.label(r, "ms", font=FONT_S).pack(side="left", padx=4)

        r = tk.Frame(body, bg=PANEL)
        r.pack(fill="x", pady=2)
        self.label(r, "실행 키").pack(side="left", padx=(0, 8))
        self.chip(r, lambda: c["trigger"], self.setter_for(c, "trigger"), mods=True,
                  clearable=True).pack(side="left")

        r = tk.Frame(body, bg=PANEL)
        r.pack(fill="x", pady=2)
        self.label(r, "스킬이 다 나가면 넘락 다시 걸기").pack(side="left", padx=(0, 8))
        self.toggle(r, lambda: c["relock"], self.setter_for(c, "relock")).pack(side="left")

        r = tk.Frame(body, bg=PANEL)
        r.pack(fill="x", pady=2)
        self.label(r, "앞에 누를 키").pack(side="left", padx=(0, 8))
        self.chip(r, lambda: c["pre"],
                  lambda b: (c.__setitem__("pre", b), self.refresh_pre_buttons()),
                  mods=True, style="dark", clearable=True).pack(side="left")

        name_labels = []
        for sk in c["skills"]:
            line = tk.Frame(body, bg=PANEL)
            line.pack(fill="x", pady=2)
            nv = tk.StringVar(value=sk["name"])
            lbl_holder = {}

            def on_name(*_, sk=sk, nv=nv, lbl_holder=lbl_holder):
                sk["name"] = nv.get()
                if "lbl" in lbl_holder:
                    lbl_holder["lbl"].config(text=nv.get()[:6] + " 후")

            nv.trace_add("write", on_name)
            tk.Entry(line, textvariable=nv, width=13, bg=CARD, fg=FG, insertbackground=FG,
                     relief="flat", font=FONT).pack(side="left", ipady=3)
            self.chip(line, lambda sk=sk: sk["key"], self.setter_for(sk, "key"), mods=True,
                      style="dark", empty="키 지정").pack(side="left", padx=6)
            pb = tk.Button(line, relief="flat", bd=0, font=FONT_S, bg=PANEL, activebackground=PANEL,
                           cursor="hand2", width=9)

            def toggle_pre(sk=sk):
                sk["pre"] = not sk["pre"]
                self.refresh_pre_buttons()

            pb.config(command=toggle_pre)
            pb.pack(side="right")
            self.pre_btns.append((pb, sk))
            name_labels.append((sk, lbl_holder))

        tk.Label(body, text="딜레이 (ms)", bg=PANEL, fg=BLUE, font=FONT_B).pack(anchor="w", pady=(10, 0))
        tk.Label(body, text="앞 키가 표시된 스킬은 그 스킬 앞에 앞 키를 먼저 누릅니다 ('— 표시'는 안 누름)",
                 bg=PANEL, fg=DIM, font=FONT_S, wraplength=330, justify="left").pack(anchor="w")
        grid = tk.Frame(body, bg=PANEL)
        grid.pack(fill="x", pady=(6, 0))
        cells = [(sk, h) for sk, h in name_labels[:2]] + ["pre"] + \
                [(sk, h) for sk, h in name_labels[2:5]]
        for idx, item in enumerate(cells):
            cell = tk.Frame(grid, bg=PANEL)
            cell.grid(row=idx // 3, column=idx % 3, padx=4, pady=3, sticky="w")
            if item == "pre":
                self.pre_delay_label = tk.Label(cell, text="", bg=PANEL, fg=DIM, font=FONT_S)
                self.pre_delay_label.pack(side="left", padx=(0, 4))
                self.entry(cell, c, "pre_delay", int, 5).pack(side="left")
            else:
                sk, holder = item
                lbl = tk.Label(cell, text=sk["name"][:6] + " 후", bg=PANEL, fg=DIM, font=FONT_S)
                lbl.pack(side="left", padx=(0, 4))
                holder["lbl"] = lbl
                self.entry(cell, sk, "delay", int, 5).pack(side="left")
        self.refresh_pre_buttons()

    # ---- 왼쪽 열
    def _build_left(self, parent):
        c = self.cfg

        outer, body = self.card(parent, "게임 창")
        outer.pack(fill="x", pady=(0, 10))
        self.game_label = self.label(body, c["game_title"] or "고르지 않음", fg=FG)
        self.game_label.pack(side="left")
        self.button(body, "창 고르기", self.pick_window).pack(side="right")

        outer, body = self.card(parent, "작동 키", "거는 키 · 푸는 키")
        outer.pack(fill="x", pady=(0, 10))
        r1 = tk.Frame(body, bg=PANEL)
        r1.pack(fill="x", pady=2)
        self.label(r1, "거는 키").pack(side="left", padx=(0, 8))
        self.chip(r1, lambda: c["lock_trigger"], self.setter_for(c, "lock_trigger"),
                  numpad_only=False).pack(side="left")
        r2 = tk.Frame(body, bg=PANEL)
        r2.pack(fill="x", pady=2)
        self.label(r2, "푸는 키").pack(side="left", padx=(0, 8))
        self.chip(r2, lambda: c["unlock_trigger"], self.setter_for(c, "unlock_trigger"),
                  clearable=True).pack(side="left")
        self.button(r2, "지금 풀기", lambda: self.run_async(self.act_unlock)
                    ).pack(side="right")

        outer, body = self.card(parent, "걸 키", "위에서부터 차례로 · 키를 눌러 변경")
        outer.pack(fill="x", pady=(0, 10))
        self.lock_frame = tk.Frame(body, bg=PANEL)
        self.lock_frame.pack(fill="x")
        self.rebuild_lockkeys()

        outer, body = self.card(parent, "속도", "각 단계 사이 기다리는 시간")
        outer.pack(fill="x", pady=(0, 10))
        r = tk.Frame(body, bg=PANEL)
        r.pack(fill="x", pady=2)
        self.label(r, "걸기 전에 게임 창 껐다 켜기").pack(side="left", padx=(0, 8))
        self.toggle(r, lambda: c["refocus"], self.setter_for(c, "refocus")).pack(side="left")
        r = tk.Frame(body, bg=PANEL)
        r.pack(fill="x", pady=(6, 2))
        self.label(r, "단계 대기").pack(side="left", padx=(0, 8))
        self.entry(r, c, "step_ms", int, 6).pack(side="left")
        self.label(r, "ms  (걸리지 않으면 300~500으로 늘려 보세요)", font=FONT_S
                   ).pack(side="left", padx=6)
        r = tk.Frame(body, bg=PANEL)
        r.pack(fill="x", pady=(6, 2))
        self.label(r, "회복·버프 키 누름").pack(side="left", padx=(0, 8))
        self.entry(r, c, "press_ms", int, 5).pack(side="left")
        self.label(r, "ms   Ctrl 먼저", font=FONT_S).pack(side="left", padx=6)
        self.entry(r, c, "lead_ms", int, 5).pack(side="left")
        self.label(r, "ms", font=FONT_S).pack(side="left", padx=4)
        self.label(body, "회복이 가끔 안 먹으면 두 값을 늘려 보세요 (예: 100 / 120)", font=FONT_S
                   ).pack(anchor="w", pady=(2, 0))

        outer, body = self.card(parent, "입력 복구", "맵 이동·끊김 대비")
        outer.pack(fill="x", pady=(0, 10))
        r = tk.Frame(body, bg=PANEL)
        r.pack(fill="x", pady=2)
        self.label(r, "자동 복구").pack(side="left", padx=(0, 8))
        self.toggle(r, lambda: c["auto_recover"], self.setter_for(c, "auto_recover")).pack(side="left")
        self.label(r, "복구 때 창 껐다 켜기").pack(side="left", padx=(14, 6))
        self.toggle(r, lambda: c["recover_refocus"], self.setter_for(c, "recover_refocus")).pack(side="left")
        r = tk.Frame(body, bg=PANEL)
        r.pack(fill="x", pady=(6, 2))
        self.label(r, "회복 키를").pack(side="left")
        self.entry(r, c, "recover_presses", int, 4).pack(side="left", padx=4)
        self.label(r, "번 눌러도 막대가 안 오르면 복구", font=FONT_S).pack(side="left")
        r = tk.Frame(body, bg=PANEL)
        r.pack(fill="x", pady=(6, 2))
        self.label(r, "복구 키").pack(side="left", padx=(0, 8))
        self.chip(r, lambda: c["recover_key"], self.setter_for(c, "recover_key"),
                  clearable=True).pack(side="left")
        self.button(r, "지금 복구", lambda: self.run_async(self.act_recover)).pack(side="right")
        self.label(body, "막대가 까맣게 됐다 돌아오면(맵 이동)도 자동으로 복구해요.", font=FONT_S
                   ).pack(anchor="w", pady=(4, 0))

        outer, body = self.card(parent, "로그")
        outer.pack(fill="x")
        self.log_text = tk.Text(body, height=8, width=44, bg="#14161c", fg=FG, relief="flat",
                                font=("Consolas", 9), wrap="word", state="disabled")
        self.log_text.pack(fill="x")
        self.button(body, "로그 복사", self.copy_log).pack(anchor="e", pady=(6, 0))

    def rebuild_lockkeys(self):
        f = self.lock_frame
        for w in f.winfo_children():
            w.destroy()
        keys = self.cfg["lock_keys"]
        dl = self.cfg["lock_delays"]
        for col, t in enumerate(["순서", "키", "동작", "대기/누름(ms)"]):
            tk.Label(f, text=t, bg=PANEL, fg=DIM, font=FONT_S).grid(row=0, column=col, padx=4, pady=2)
        for idx, vk in enumerate(keys):
            r = idx + 1
            tk.Label(f, text=str(r), bg=PANEL, fg=FG, font=FONT).grid(row=r, column=0, padx=4)
            tk.Button(f, text=key_name(vk), command=lambda i=idx: self.replace_lockkey(i),
                      relief="flat", bd=0, font=FONT_B, bg=CARD, fg=FG, activebackground=CARD,
                      padx=8, pady=3, cursor="hand2", width=9).grid(row=r, column=1, padx=4, pady=2)
            tk.Label(f, text="누른 채 유지", bg=PANEL, fg=DIM, font=FONT_S).grid(row=r, column=2, padx=4)
            var = tk.StringVar(value=str(dl.get(str(vk), self.cfg["step_ms"])))
            var.trace_add("write", lambda *_, vk=vk, var=var: self._set_lock_ms(vk, var.get()))
            tk.Entry(f, textvariable=var, width=6, bg=CARD, fg=FG, insertbackground=FG,
                     relief="flat", justify="center", font=FONT).grid(row=r, column=3, padx=4)
            for c, (txt, cmd) in enumerate((("▲", lambda i=idx: self.move_lockkey(i, -1)),
                                            ("▼", lambda i=idx: self.move_lockkey(i, 1)),
                                            ("✕", lambda i=idx: self.remove_lockkey(i)))):
                tk.Button(f, text=txt, command=cmd, relief="flat", bd=0, font=FONT_S, bg=CARD,
                          fg=DIM, activebackground=CARD, width=2, cursor="hand2"
                          ).grid(row=r, column=4 + c, padx=1)
        add = tk.Button(f, text="+ 키 추가", command=self.add_lockkey, relief="flat", bd=0,
                        font=FONT, bg=PANEL, fg=DIM, activebackground=PANEL, pady=4, cursor="hand2",
                        highlightthickness=1, highlightbackground=CARD)
        add.grid(row=len(keys) + 1, column=0, columnspan=4, padx=3, pady=(6, 2), sticky="ew")

    def _set_lock_ms(self, vk, text):
        try:
            self.cfg["lock_delays"][str(vk)] = max(0, int(text))
        except ValueError:
            pass

    def add_lockkey(self):
        def done(b):
            if b["vk"] in self.cfg["lock_keys"]:
                self.log(f"{key_name(b['vk'])}은(는) 이미 걸 키에 있어요.")
            else:
                self.cfg["lock_keys"].append(b["vk"])
            self.rebuild_lockkeys()
        self.begin_capture(done, self.rebuild_lockkeys, False, True)
        self.log("추가할 넘패드 키를 누르세요. (취소: Esc)")

    def replace_lockkey(self, idx):
        def done(b):
            keys = self.cfg["lock_keys"]
            if b["vk"] in keys and keys[idx] != b["vk"]:
                self.log(f"{key_name(b['vk'])}은(는) 이미 걸 키에 있어요. (같은 키가 두 번 눌리지 않게 막았어요)")
            else:
                old = keys[idx]
                keys[idx] = b["vk"]
                if old != b["vk"]:
                    self.cfg["lock_delays"].pop(str(old), None)
            self.rebuild_lockkeys()
        self.begin_capture(done, self.rebuild_lockkeys, False, True)
        self.log("바꿀 넘패드 키를 누르세요. (취소: Esc)")

    def move_lockkey(self, idx, d):
        keys = self.cfg["lock_keys"]
        j = idx + d
        if 0 <= j < len(keys):
            keys[idx], keys[j] = keys[j], keys[idx]
            self.rebuild_lockkeys()

    def remove_lockkey(self, idx):
        vk = self.cfg["lock_keys"].pop(idx)
        self.cfg["lock_delays"].pop(str(vk), None)
        self.rebuild_lockkeys()

    def copy_log(self):
        self.root.clipboard_clear()
        self.root.clipboard_append(self.log_text.get("1.0", "end"))
        self.log("로그를 복사했습니다.")

    def pick_window(self):
        wins = [(h, t) for h, t in list_windows() if t != self.root.title()]
        top = tk.Toplevel(self.root)
        top.title("게임 창 고르기")
        top.configure(bg=BG)
        top.attributes("-topmost", True)
        lb = tk.Listbox(top, width=60, height=16, bg=PANEL, fg=FG, selectbackground=BLUE,
                        relief="flat", font=FONT)
        lb.pack(padx=10, pady=10)
        for _h, t in wins:
            lb.insert("end", t)

        def choose(_e=None):
            sel = lb.curselection()
            if not sel:
                return
            title = wins[sel[0]][1]
            self.cfg["game_title"] = title
            self.game_label.config(text=title, fg=FG)
            self.log(f"게임 창: {title}")
            top.destroy()

        lb.bind("<Double-Button-1>", choose)
        self.button(top, "선택", choose, bg=BLUE, fg="#04142b").pack(pady=(0, 10))
        if not wins:
            self.log("창 목록을 가져오지 못했습니다. (Windows에서 실행해 주세요)")

    # ---- 가운데 열
    def _build_mid(self, parent):
        c = self.cfg

        outer, body = self.card(parent, "버프", "정해진 초마다 키 한 번")
        outer.pack(fill="x", pady=(0, 10))
        r = tk.Frame(body, bg=PANEL)
        r.pack(fill="x", pady=(0, 6))
        self.label(r, "켜고 끄는 키").pack(side="left", padx=(0, 8))
        self.chip(r, lambda: c["buff_toggle"], self.setter_for(c, "buff_toggle"),
                  clearable=True).pack(side="left")
        self.label(r, "켤 때 바로").pack(side="left", padx=(12, 6))
        self.toggle(r, lambda: c["buff_now"], self.setter_for(c, "buff_now")).pack(side="left")

        for i, row in enumerate(c["buffs"]):
            line = tk.Frame(body, bg=PANEL)
            line.pack(fill="x", pady=2)
            self.toggle(line, lambda row=row: row["on"], self.setter_for(row, "on")
                        ).pack(side="left")
            ch = self.chip(line, lambda row=row: row["key"], self.setter_for(row, "key"),
                           mods=True, style="dark", clearable=True)
            ch.pack(side="left", padx=6)
            tk.Frame(line, bg=PANEL).pack(side="left", expand=True)
            self.entry(line, row, "sec", int, 5).pack(side="left")
            self.label(line, "초마다", font=FONT_S).pack(side="left", padx=(4, 0))

        self.buff_run_btn = self.button(body, "", self.toggle_buff)
        self.buff_run_btn.pack(fill="x", pady=(8, 0), ipady=4)

        s = c["summon"]
        outer, body = self.card(parent, "소환", "누를 때만 · 마법 키 → 이름 → Enter")
        outer.pack(fill="x")
        r = tk.Frame(body, bg=PANEL)
        r.pack(fill="x", pady=2)
        self.label(r, "마법 키").pack(side="left", padx=(0, 8))
        self.chip(r, lambda: s["magic"], self.setter_for(s, "magic"), mods=True,
                  style="dark", clearable=True).pack(side="left")
        tk.Frame(r, bg=PANEL).pack(side="left", expand=True)
        self.entry(r, s, "interval", float, 5).pack(side="left")
        self.label(r, "초 간격", font=FONT_S).pack(side="left", padx=4)

        r = tk.Frame(body, bg=PANEL)
        r.pack(fill="x", pady=6)
        name_var = tk.StringVar(value=s["name"])
        name_var.trace_add("write", lambda *_: s.__setitem__("name", name_var.get()))
        tk.Entry(r, textvariable=name_var, width=10, bg=CARD, fg=FG, insertbackground=FG,
                 relief="flat", font=FONT).pack(side="left", padx=(0, 8), ipady=3)
        self.chip(r, lambda: s["trigger"], self.setter_for(s, "trigger"),
                  clearable=True).pack(side="left")
        tk.Frame(r, bg=PANEL).pack(side="left", expand=True)
        self.entry(r, s, "count", int, 4).pack(side="left")
        self.label(r, "마리", font=FONT_S).pack(side="left", padx=4)

        r = tk.Frame(body, bg=PANEL)
        r.pack(fill="x")
        self.label(r, "소환 키를 누르면 적어 둔 마리 수만큼 부릅니다.  끝나면 넘락", font=FONT_S
                   ).pack(side="left")
        self.toggle(r, lambda: s["relock"], self.setter_for(s, "relock")).pack(side="right")

    # ---- 오른쪽 열
    def _build_right(self, parent):
        c = self.cfg
        outer, body = self.card(parent, "본캐 체력·마력", "막대를 읽어 키 누르기")
        outer.pack(fill="x")
        r = tk.Frame(body, bg=PANEL)
        r.pack(fill="x", pady=(0, 6))
        self.label(r, "켜고 끄는 키").pack(side="left", padx=(0, 8))
        self.chip(r, lambda: c["monitor_toggle"], self.setter_for(c, "monitor_toggle"),
                  clearable=True).pack(side="left")

        self._build_rule(body, "hp", "본캐 체력이 낮으면 (자힐)", RED, "막대 지정", True)
        self._build_rule(body, "mp", "본캐 마력이 낮으면 (공력증강)", BLUE, "막대 지정", True)
        self._build_rule(body, "dark", "어두워지면 (시력회복)", "#b58cff", "그림 칸 지정", False)

        self.mon_run_btn = self.button(body, "", self.toggle_monitor)
        self.mon_run_btn.pack(fill="x", pady=(8, 0), ipady=4)

        outer2, body2 = self.card(parent, "소환수 체력·마력", "소환수 정보창의 막대 읽기")
        outer2.pack(fill="x", pady=(10, 0))
        r = tk.Frame(body2, bg=PANEL)
        r.pack(fill="x", pady=(0, 6))
        self.label(r, "켜고 끄는 키").pack(side="left", padx=(0, 8))
        self.chip(r, lambda: c["smonitor_toggle"], self.setter_for(c, "smonitor_toggle"),
                  clearable=True).pack(side="left")
        self._build_rule(body2, "shp", "소환수 체력이 낮으면", "#ff9a4d", "막대 지정", True)
        self._build_rule(body2, "smp", "소환수 마력이 낮으면", "#4dd0e1", "막대 지정", True)
        self.smon_run_btn = self.button(body2, "", self.toggle_summon_monitor)
        self.smon_run_btn.pack(fill="x", pady=(8, 0), ipady=4)
        tk.Label(parent, bg=BG, fg=DIM, font=FONT_S, justify="left", wraplength=330,
                 text="막대는 '가득 찼을 때' 지정하세요. 그 모습을 기준으로 줄어든 만큼을 읽습니다 "
                      "(왼쪽/오른쪽 어느 쪽부터 줄어도 되고, 막대 위 숫자 글자는 무시합니다).\n"
                      "소환수 막대는 소환수 정보창(이름과 빨강·파랑 막대가 나오는 곳)을 가득 찼을 때 지정하세요. "
                      "소환수가 없거나 체력이 0%면 누르지 않습니다.\n"
                      "그림 칸은 채팅·소지품 칸을 빼고 지정하세요.\n"
                      "게임 창이 맨 앞일 때만 누릅니다 (마력 → 체력 → 시력 순).\n"
                      "게임 창을 옮기거나 해상도를 바꾸면 다시 지정해야 합니다."
                 ).pack(anchor="w", pady=(8, 0))
        self._build_combo(parent)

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

        self.button(l2, region_text, lambda: self.pick_region(kind, is_bar, refresh_ok)
                    ).pack(side="left")
        ok.pack(side="left", padx=6)
        refresh_ok()
        keyf = tk.Frame(l2, bg=PANEL)
        keyf.pack(side="right")
        self.mod_button(keyf, r).pack(side="left", padx=(0, 4))
        self.chip(keyf, lambda: ({"vk": r["vk"], "mods": []} if r.get("vk") else None),
                  lambda b: r.__setitem__("vk", b["vk"] if b else None),
                  mods=False, style="dark", empty="키 지정", clearable=True).pack(side="left")

        l3 = tk.Frame(inner, bg=PANEL)
        l3.pack(fill="x")
        self.entry(l3, r, "thr", int, 4).pack(side="left")
        self.label(l3, "% 아래면 누르고," if is_bar else "% 넘게 검으면,", font=FONT_S
                   ).pack(side="left", padx=4)
        self.entry(l3, r, "interval", float, 4).pack(side="left")
        self.label(l3, "초 간격", font=FONT_S).pack(side="left", padx=4)
        self.button(l3, "키 시험", lambda: self.run_async(self.test_key, rule_binding(r))
                    ).pack(side="right")
        self.button(l3, "지금 읽기", lambda: self.read_now(kind)).pack(side="right", padx=6)

        status = tk.Label(inner, text="감시 꺼짐 — 켜면 동작합니다", bg=PANEL, fg=DIM,
                          font=FONT_S, anchor="w")
        status.pack(fill="x", pady=(4, 0))
        self.meter[kind] = (meter, status)

    MON_GROUPS = {"main": ("mp", "hp", "dark"), "summon": ("smp", "shp")}

    def show_meters(self, texts, group="main"):
        on = self.mon_on if group == "main" else self.smon_on
        for kind in self.MON_GROUPS[group]:
            if kind not in self.meter:
                continue
            meter, status = self.meter[kind]
            if not on:
                meter.config(text="")
                status.config(text="감시 꺼짐 — 켜면 동작합니다", fg=DIM)
            elif kind in texts:
                meter.config(text=texts[kind])
                status.config(text="감시 중", fg=GREEN)
            else:
                meter.config(text="")
                status.config(text="감시 안 함 (지정 안 됨/꺼짐)", fg=DIM)

    # ------------------------------------------------------------ 영역 지정
    def pick_region(self, kind, is_bar, refresh_ok):
        if ImageGrab is None:
            self.log("Pillow가 없어서 화면 영역을 읽을 수 없습니다.")
            return
        hint = ("가득 찬 막대를 드래그로 감싸세요" if is_bar
                else "어두워짐을 확인할 화면 영역을 드래그로 감싸세요")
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
                        r["snap"] = snap_encode(img)
                        self._snap_cache.pop(kind, None)
                        pct = bar_percent(img, snap_decode(r["snap"]))
                        self.log(f"{RULE_NAMES[kind]} 막대 지정: 영역 {tuple(box)} "
                                 f"(가득 찬 모습을 기준으로 저장, 지금 {pct:.0f}%)")
                    else:
                        d, t = dark_stats(img)
                        self.log(f"그림 칸 지정: 영역 {tuple(box)} (지금 검정 {d}/{t})")
                except Exception as e:
                    self.log(f"영역 지정 실패: {e}")
                refresh_ok()
            self.root.after(300, finish)   # 반투명 덮개가 사라진 뒤 캡처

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
