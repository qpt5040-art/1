"""
손목 보호 도우미 (Windows)

설치:  pip install pynput pillow
실행:  python wrist_helper.py

[기능]
- 넘락: '거는 키'를 누르면 걸 키(넘패드)들을 넘락으로 걸고, '푸는 키'를 누르면 풀어줍니다.
- 버프: 정해진 초마다 키를 눌러줍니다. (켜고 끄는 키 / 켤 때 바로 실행)
- 소환: 소환 키를 누르면 [마법 키 -> 이름 입력 -> Enter]를 지정한 마리 수만큼 실행하고, 끝나면 넘락을 다시 겁니다.
- 체력·마력: 화면의 막대(체력/마력)와 어두워짐(시력)을 읽어서, 기준 아래/이상이면 지정한 키를 누릅니다.
- 경험치 미터기: 화면의 경험치 숫자를 읽어서 얻은 양/시간당/최근 5분/목표까지 남은 시간을 보여줍니다.
  (읽기 전용 - 키를 보내지 않습니다)  사냥터별 기록 저장, 맵 이름 인식.
- 화면 키패드: 마우스로 누르는 넘패드 (넘패드가 없는 키보드용).
- 전체 켜기/끄기 단축키, 게임 창에서만 동작, 로그, 설정 자동 저장.

[안전장치]
- 자동으로 누르는 키(버프/체력/마력/시력)는 '게임 창이 맨 앞일 때만' 보냅니다.
  (게임 창을 먼저 골라야 동작합니다)
- 이 프로그램이 직접 보낸 키 입력은 단축키로 다시 인식하지 않습니다.
"""

import copy
import ctypes
import datetime
import json
import os
import queue
import re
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


def key_name(vk):
    return KEYS.get(vk, {}).get("name") or f"VK{vk:02X}"


def fmt_binding(b):
    if not b:
        return ""
    return " + ".join([key_name(m) for m in b.get("mods", [])] + [key_name(b["vk"])])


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


def send_binding(b, hold=0.03):
    """(수식키 + 키) 조합을 한 번 누릅니다."""
    if not b:
        return
    mods = [m for m in b.get("mods", []) if m not in GENERIC_MODS]
    for m in mods:
        key_event(m, False)
    if mods:
        time.sleep(0.02)
    key_event(b["vk"], False)
    time.sleep(hold)
    key_event(b["vk"], True)
    for m in reversed(mods):
        key_event(m, True)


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
        return True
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


def dominant_color(img):
    """영역에서 가장 많은 색 (막대가 가득 찼을 때의 막대 색)"""
    w, h = img.size
    colors = img.getcolors(maxcolors=w * h + 1) or []
    if not colors:
        return (0, 0, 0)
    bins = {}
    for cnt, (r, g, b) in colors:
        k = (r // 16, g // 16, b // 16)
        a = bins.setdefault(k, [0, 0, 0, 0])
        a[0] += cnt
        a[1] += r * cnt
        a[2] += g * cnt
        a[3] += b * cnt
    best = max(bins.values(), key=lambda a: a[0])
    n = best[0]
    return (best[1] // n, best[2] // n, best[3] // n)


def bar_ratio(img, ref, tol=75):
    """막대가 얼마나 차 있는지(0~1). 막대 색과 비슷한 세로줄의 비율."""
    w, h = img.size
    px = img.load()
    t2 = tol * tol
    filled = 0
    for x in range(w):
        match = 0
        for y in range(h):
            r, g, b = px[x, y][:3]
            if (r - ref[0]) ** 2 + (g - ref[1]) ** 2 + (b - ref[2]) ** 2 <= t2:
                match += 1
        if match * 2 >= h:
            filled += 1
    return filled / w if w else 0.0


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
#  숫자 읽기 (경험치 미터기) - 화면에 보이는 숫자를 글자 모양으로 알아봅니다 (읽기 전용)
# ---------------------------------------------------------------------
GW, GH = 10, 14
DEFAULT_GLYPHS = {   # 이 게임 글꼴의 기본 글자 모양 ('숫자 학습'으로 내 화면에 맞게 보정 가능)
    "0": ["00011110000011111100001111110011110011111110000111111000011111100001111110000111111000011111100001111111001111001111110000111111000001111000"],
    "1": ["00011110000011111000001111100011111110001111111000000111100000011110000001111000000111100000011110000001111000001111111111111111111111111100"],
    "2": ["00011110000011111100011111111011100011101110001110000000111000000011100000011110000011100000011100000001110000011111111111111111111111111110"],
    "3": ["00011111110011111111011111111100000011100000011100000011100000011110000001111000000011111000000111100000001110011111111011111111001111111000"],
    "4": ["00000001110000001111000001111100011111110001111111001110011111110001111111001111111111111111111111111111111111000000011100000001110000000111"],
    "5": ["00011111110001111111000111111001110000000111100000011111100001111111100111111110000000111000001111100000111110011111100011111100001111110000"],
    "6": ["00000111110000111111000111110000111000000011100000001111110011110011111110000111111000011111100111111111011111111111110011111111000011111000"],
    "7": ["00111111111111111111111111111100000011110000001111000001110000011110000001111000001110000011111000001111100000111000000011100000001110000000"],
    "8": ["00011111100011111111011100011101110011110011111111000111111001111110000111111000111000111011100011101110001110111011111011111111000111111000"],
    "9": ["00011111000001111110001110011111111001111110000111111000011111100001111111111111111111111100111111000011111100000001110000000110000011111000"],
    "억": ["01110000111111100011110011011111001101111100110111011100000100000000000000000000111111111111111111111111111111000000011100000001110000000111"],
    "만": ["11111101101111110111111011011111101101111110110111111111011000000000000000000000111000000011100000001110000000111111111111111111111111111111"],
}


def ham(a, b):
    return sum(1 for p, q in zip(a, b) if p != q)


def _otsu(hist, total):
    sum_all = sum(i * c for i, c in enumerate(hist))
    wb = sb = 0
    best, thr = -1.0, 128
    for t in range(256):
        wb += hist[t]
        if wb == 0:
            continue
        wf = total - wb
        if wf == 0:
            break
        sb += t * hist[t]
        mb, mf = sb / wb, (sum_all - sb) / wf
        between = wb * wf * (mb - mf) ** 2
        if between > best:
            best, thr = between, t
    return thr


def text_mask(img):
    """글자 부분만 흰색(255)으로 남긴 흑백 이미지. 초록 글자를 먼저 찾고, 없으면 '밝은 글자'로."""
    px = img.load()
    w, h = img.size
    m = Image.new("L", (w, h), 0)
    mp = m.load()
    n = 0
    for y in range(h):
        for x in range(w):
            r, g, b = px[x, y][:3]
            if g > r + 8 and g > b + 8:
                mp[x, y] = 255
                n += 1
    if n >= 12:
        return m
    hist = [0] * 256
    for y in range(h):
        for x in range(w):
            r, g, b = px[x, y][:3]
            hist[int(0.299 * r + 0.587 * g + 0.114 * b)] += 1
    thr = _otsu(hist, w * h)
    acc, p98 = 0, 255
    for i in range(256):                      # 가장 밝은 2%의 밝기 -> 글자 색 근처만 남김
        acc += hist[i]
        if acc >= 0.98 * w * h:
            p98 = i
            break
    thr = max(thr, int(0.78 * p98))
    for y in range(h):
        for x in range(w):
            r, g, b = px[x, y][:3]
            if 0.299 * r + 0.587 * g + 0.114 * b > thr:
                mp[x, y] = 255
    return m


def text_segments(mask, min_pixels=8):
    """글자 하나하나의 가로 범위 [(시작, 끝)]"""
    w, h = mask.size
    px = mask.load()
    col = [sum(1 for y in range(h) if px[x, y]) for x in range(w)]
    segs, start = [], None
    for x in range(w + 1):
        on = x < w and col[x] > 0
        if on and start is None:
            start = x
        if (not on) and start is not None:
            if sum(col[start:x]) >= min_pixels:
                segs.append((start, x - 1))
            start = None
    if len(segs) >= 3:                       # 너무 좁은 조각(잡티)은 버림
        widths = sorted(b - a + 1 for a, b in segs)
        med = widths[len(widths) // 2]
        segs = [(a, b) for a, b in segs if (b - a + 1) >= 0.4 * med]
    return segs


def glyph_bits(mask, seg):
    a, b = seg
    w, h = mask.size
    px = mask.load()
    ys = [y for y in range(h) for x in range(a, b + 1) if px[x, y]]
    y0, y1 = min(ys), max(ys)
    g = mask.crop((a, y0, b + 1, y1 + 1)).resize((GW, GH), Image.BILINEAR)
    gp = g.load()
    return "".join("1" if gp[x, y] >= 110 else "0" for y in range(GH) for x in range(GW))


def read_text(img, extra=None):
    """이미지 속 숫자/단위(억·만)를 문자열로. 모르는 글자는 '?'"""
    m = text_mask(img)
    segs = text_segments(m)
    db = {c: list(v) for c, v in DEFAULT_GLYPHS.items()}
    for c, v in (extra or {}).items():
        db.setdefault(c, []).extend(v)
    out = []
    for sg in segs:
        bits = glyph_bits(m, sg)
        d, ch = min((ham(bits, t), c) for c, v in db.items() for t in v)
        out.append(ch if d <= 48 else "?")
    return "".join(out)


def learn_glyphs(img, text, store, cap=6):
    """화면의 숫자와 사용자가 적은 숫자를 짝지어 글자 모양을 배웁니다."""
    chars = [c for c in text if not c.isspace() and c != ","]
    m = text_mask(img)
    segs = text_segments(m)
    if len(segs) != len(chars):
        return False, len(segs), len(chars)
    for ch, sg in zip(chars, segs):
        lst = store.setdefault(ch, [])
        bits = glyph_bits(m, sg)
        if bits not in lst:
            lst.append(bits)
        del lst[:-cap]
    return True, len(segs), len(chars)


def parse_kr(text):
    """'406억6186만' / '1억 5682만' / '120억' / '603000' -> 정수. 못 읽으면 None"""
    t = re.sub(r"[\s,]", "", str(text or ""))
    mt = re.fullmatch(r"(?:(\d+)억)?(?:(\d+)만)?(\d+)?", t)
    if not t or not mt:
        return None
    a, b, c = mt.groups()
    return int(a or 0) * 10 ** 8 + int(b or 0) * 10 ** 4 + int(c or 0)


def fmt_kr(n):
    n = int(n)
    neg = n < 0
    n = abs(n)
    eok, rem = divmod(n, 10 ** 8)
    man, rest = divmod(rem, 10 ** 4)
    parts = []
    if eok:
        parts.append(f"{eok}억")
    if man:
        parts.append(f"{man}만")
    if rest or not parts:
        parts.append(str(rest))
    return ("-" if neg else "") + " ".join(parts)


def fmt_time(sec):
    sec = int(max(0, sec))
    return f"{sec // 3600:02d}:{sec % 3600 // 60:02d}:{sec % 60:02d}"


def fmt_dur(sec):
    sec = int(max(0, sec))
    h, m = sec // 3600, sec % 3600 // 60
    return f"{h}시간 {m}분" if h else f"{m}분"


def ahash(img, w=24, h=6):
    """맵 이름 같은 작은 그림을 알아보기 위한 지문(밝기 평균 기준 0/1)"""
    g = img.convert("L").resize((w, h), Image.BILINEAR)
    data = list(g.tobytes())
    mean = sum(data) / len(data)
    return "".join("1" if p > mean else "0" for p in data)


class ExpMeter:
    """경험치 계산 (화면에서 읽은 값만 받아서 계산합니다)"""

    def __init__(self):
        self.reset()

    def reset(self):
        self.running = False
        self.acc = 0.0
        self.t_start = 0.0
        self.gained = 0
        self.last = None
        self.cur = None
        self.samples = []          # (경과 초, 누적 얻은 양)

    def elapsed(self, now):
        return self.acc + (now - self.t_start if self.running else 0.0)

    def start(self, now):
        if not self.running:
            self.running = True
            self.t_start = now

    def stop(self, now):
        if self.running:
            self.acc += now - self.t_start
            self.running = False

    def feed(self, now, value):
        self.cur = value
        if self.running and self.last is not None and value >= self.last:
            self.gained += value - self.last       # 줄어들면(레벨업 등) 그 구간은 건너뜀
        self.last = value
        if self.running:
            e = self.elapsed(now)
            self.samples.append((e, self.gained))
            self.samples = [s for s in self.samples if s[0] >= e - 900]

    def rate_per_hour(self, now):
        e = self.elapsed(now)
        return self.gained * 3600 / e if e >= 5 else None

    def recent(self, now, window=300):
        """최근 window초 동안 얻은 양과, 실제로 계산에 쓴 구간(초)"""
        e = self.elapsed(now)
        base = 0
        for t, g in self.samples:
            if t <= e - window:
                base = g
            else:
                break
        return self.gained - base, min(e, window)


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
    return {"on": True, "region": None, "ref": None, "key": None,
            "thr": thr, "interval": interval}


DEFAULT = {
    "game_title": "",
    "only_in_game": True,
    "topmost": False,
    "lock_trigger": _bind(0x6D),            # 키패드 -
    "unlock_trigger": _bind(0x6B),          # 키패드 +
    "lock_keys": [0x61, 0x63, 0x64, 0x67, 0x68, 0x69],
    "refocus": True,
    "step_ms": 150,
    "buff_toggle": _bind(0x6F),             # 키패드 /
    "buff_now": True,
    "buffs": [{"on": False, "key": None, "sec": 600} for _ in range(12)],
    "monitor_toggle": _bind(0x6A),          # 키패드 *
    "rules": {"hp": _rule(70, 0.2), "mp": _rule(50, 1.0), "dark": _rule(80, 0.3)},
    "summon": {"magic": None, "interval": 0.1, "name": "",
               "trigger": _bind(0x6E), "count": 6, "relock": True},
    "all_on": _bind(0x2D),                  # Insert
    "all_off": _bind(0x24),                 # Home
    "exp": {"region": None, "target": "", "ground": ""},
    "glyphs": {},                           # 숫자 학습으로 배운 글자 모양
    "maps": {},                             # 사냥터 이름 -> 맵 이름 그림 지문들
    "map_region": None,
    "meter_open": True,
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
#  작은 창들 (글자 입력 창 / 화면 키패드)
# ---------------------------------------------------------------------
def ask_text(root, title, prompt, initial=""):
    """간단한 글자 입력 창. 취소하면 None"""
    top = tk.Toplevel(root)
    top.title(title)
    top.configure(bg=BG)
    try:
        top.attributes("-topmost", True)
    except tk.TclError:
        pass
    tk.Label(top, text=prompt, bg=BG, fg=FG, font=FONT, justify="left").pack(padx=14, pady=(12, 6))
    var = tk.StringVar(value=initial)
    ent = tk.Entry(top, textvariable=var, width=34, bg=CARD, fg=FG, insertbackground=FG,
                   relief="flat", font=FONT)
    ent.pack(padx=14, ipady=4, fill="x")
    result = {"v": None}

    def ok(_e=None):
        result["v"] = var.get().strip()
        top.destroy()

    ent.bind("<Return>", ok)
    tk.Button(top, text="확인", command=ok, bg=BLUE, fg="#04142b", activebackground=BLUE,
              relief="flat", bd=0, font=FONT_B, padx=16, pady=4).pack(pady=12)
    ent.focus_set()
    top.grab_set()
    root.wait_window(top)
    return result["v"] or None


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
        self.exp = ExpMeter()
        self.exp_ui = {}
        self.exp_status = "읽는 중"
        self.keypad = None

        self._build_ui()
        self._apply_topmost()

        kwargs = {"win32_event_filter": self._win_filter} if IS_WIN else {}
        self.listener = keyboard.Listener(on_press=self._on_press,
                                          on_release=self._on_release, **kwargs)
        self.listener.daemon = True
        self.listener.start()

        threading.Thread(target=self.exp_loop, daemon=True).start()
        self._pump()
        self.root.after(30000, self._autosave)
        root.protocol("WM_DELETE_WINDOW", self._on_close)
        if not self.cfg["game_title"]:
            self.log("먼저 '창 고르기'로 게임 창을 골라 주세요. (자동 키 입력은 게임 창이 앞일 때만 동작합니다)")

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
        return game_focused(title)

    def run_async(self, fn, *a):
        def worker():
            if not self.busy.acquire(blocking=False):
                return
            try:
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
        if not self.hotkeys_allowed():
            return
        if self._match(c["lock_trigger"], vk):
            self.run_async(self.act_lock)
        elif self._match(c["unlock_trigger"], vk):
            self.run_async(self.act_unlock)
        elif self._match(c["summon"]["trigger"], vk):
            self.run_async(self.act_summon)
        elif self._match(c["buff_toggle"], vk):
            self.ui(self.toggle_buff)
        elif self._match(c["monitor_toggle"], vk):
            self.ui(self.toggle_monitor)
        elif self._match(c["all_on"], vk):
            self.ui(self.all_on)
        elif self._match(c["all_off"], vk):
            self.ui(self.all_off)

    # ------------------------------------------------------------ 동작: 넘락 / 소환
    def act_lock(self):
        keys = list(self.cfg["lock_keys"])
        if not keys:
            self.log("걸 키가 없습니다. '+ 키 추가'로 넘패드 키를 넣어 주세요.")
            return
        step = max(0.03, self.cfg["step_ms"] / 1000)
        refocused = False
        if self.cfg["refocus"]:
            refocused = refocus_game(self.cfg["game_title"])
            time.sleep(step)
        if not numlock_is_on():
            numlock_tap()
            time.sleep(step)
        for vk in keys:                 # 남아 있을지 모르는 눌림 상태 정리
            force_up(vk)
        time.sleep(step)
        for vk in keys:                 # 1) 걸 키를 누르고
            key_event(vk, False)
            time.sleep(step)
        numlock_tap()                   # 2) NumLock을 꺼서
        time.sleep(step)
        for vk in keys:                 # 3) 키를 뗀다 (게임은 아직 눌린 걸로 앎)
            key_event(vk, True)
            time.sleep(step)
        numlock_tap()                   # 4) NumLock을 다시 켬 (불 들어옴)
        time.sleep(step)
        self.locked = True
        self.log("넘락을 걸었습니다." + (" (게임 창을 한 번 껐다 켰습니다)" if refocused else ""))

    def act_unlock(self):
        keys = list(self.cfg["lock_keys"])
        step = max(0.03, self.cfg["step_ms"] / 1000)
        refocused = False
        if self.cfg["refocus"]:
            refocused = refocus_game(self.cfg["game_title"])
            time.sleep(step)
        if not numlock_is_on():
            numlock_tap()
            time.sleep(step)
        for vk in keys:
            force_up(vk)
            time.sleep(0.02)
        self.locked = False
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
            send_binding(b)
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
            elif not any(r["on"] and r["region"] for r in self.cfg["rules"].values()):
                self.log("지정된 감시 영역이 없습니다. '막대 지정'을 먼저 해 주세요.")
                self.mon_on = False
            else:
                if not (self.mon_thread and self.mon_thread.is_alive()):
                    self.mon_thread = threading.Thread(target=self.monitor_loop, daemon=True)
                    self.mon_thread.start()
                self.log("체력·마력 감시를 켰습니다.")
        else:
            self.log("체력·마력 감시를 껐습니다.")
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
                    send_binding(row["key"])
                    due[i] = time.time() + max(1, float(row["sec"]))
                    time.sleep(0.15)
            time.sleep(0.2)

    def monitor_loop(self):
        last = {"mp": 0.0, "hp": 0.0, "dark": 0.0}
        last_ui = 0.0
        while self.mon_on:
            texts = {}
            hits = []
            for kind in ("mp", "hp", "dark"):          # 마력 -> 체력 -> 시력 순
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
                        if not r["ref"]:
                            continue
                        pct = bar_ratio(img, r["ref"]) * 100
                        texts[kind] = f"{pct:.0f}%"
                        hit = pct < r["thr"]
                except Exception as e:
                    texts[kind] = "캡처 실패"
                    continue
                if hit and r["key"] and time.time() - last[kind] >= float(r["interval"]):
                    hits.append(kind)
            for kind in hits:
                if self.busy.locked() or not self.can_auto_send():
                    break
                r = self.cfg["rules"][kind]
                send_binding(r["key"])
                last[kind] = time.time()
                if time.time() - self._last_heal_log.get(kind, 0) > 3:
                    self._last_heal_log[kind] = time.time()
                    self.log({"hp": "체력", "mp": "마력", "dark": "시력"}[kind]
                             + f" 회복 키를 눌렀습니다 ({texts.get(kind, '')})")
            if time.time() - last_ui > 0.3:
                last_ui = time.time()
                self.ui(self.show_meters, texts)
            time.sleep(0.1)
        self.ui(self.show_meters, {})

    # ------------------------------------------------------------ UI 부품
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
        self.meter_btn = self.button(head, "미터 창 닫기", self.toggle_meter)
        self.meter_btn.pack(side="right", padx=4)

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

        self.meter_wrap = tk.Frame(root, bg=BG)
        self._build_exp(self.meter_wrap)
        self._apply_meter()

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
            self.meter_wrap.pack_forget()
            self.bottom.pack_forget()
            self.collapse_btn.config(text="펴기")
        else:
            self.collapsed = False
            self.body.pack(fill="both", expand=True, padx=14)
            if self.cfg["meter_open"]:
                self.meter_wrap.pack(fill="x", padx=14, pady=(10, 0))
            self.bottom.pack(fill="x", padx=14, pady=(10, 12))
            self.collapse_btn.config(text="접기")

    def refresh_run_state(self):
        on = self.buff_on or self.mon_on
        parts = []
        if self.buff_on:
            parts.append("버프")
        if self.mon_on:
            parts.append("감시")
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

    # ------------------------------------------------------------ 경험치 미터기 (읽기 전용)
    def _build_exp(self, parent):
        e = self.cfg["exp"]
        outer, body = self.card(parent, "경험치 미터기",
                                "화면의 숫자를 읽기만 합니다 · 프로그램 창이 숫자를 가리지 않게 두세요")
        outer.pack(fill="x")

        r1 = tk.Frame(body, bg=PANEL)
        r1.pack(fill="x", pady=(0, 8))
        self.button(r1, "숫자 영역 지정", self.pick_exp_region).pack(side="left")
        self.button(r1, "숫자 학습", self.learn_digits).pack(side="left", padx=6)
        self.button(r1, "맵 이름 지정", self.set_map_name).pack(side="left")
        self.button(r1, "맵 영역 다시", self.repick_map_region).pack(side="left", padx=6)

        self.exp_start_btn = self.button(r1, "시작", self.exp_toggle, bg=YELLOW, fg="#2b1d00")
        self.exp_start_btn.pack(side="right")
        self.button(r1, "초기화", self.exp_reset).pack(side="right", padx=6)
        self.button(r1, "기록 보기", self.show_records).pack(side="right")
        self.button(r1, "기록", self.save_record).pack(side="right", padx=6)
        self.button(r1, "▾", self.pick_ground).pack(side="right")
        self.ground_var = tk.StringVar(value=e["ground"])
        self.ground_var.trace_add("write", lambda *_: e.__setitem__("ground", self.ground_var.get()))
        tk.Entry(r1, textvariable=self.ground_var, width=12, bg=CARD, fg=FG, insertbackground=FG,
                 relief="flat", font=FONT).pack(side="right", padx=(0, 2), ipady=3)
        self.label(r1, "사냥터").pack(side="right", padx=(0, 6))

        grid = tk.Frame(body, bg=PANEL)
        grid.pack(fill="x", pady=(2, 8))
        for i, (key, cap) in enumerate((("cur", "현재"), ("gain", "얻음"), ("elapsed", "경과"),
                                        ("rate", "시간당"), ("recent", "최근 5분"))):
            grid.grid_columnconfigure(i, weight=1, uniform="stat")
            cell = tk.Frame(grid, bg=PANEL)
            cell.grid(row=0, column=i, sticky="ew", padx=4)
            tk.Label(cell, text=cap, bg=PANEL, fg=DIM, font=FONT_S).pack()
            v = tk.Label(cell, text="--", bg=PANEL, fg=FG, font=("맑은 고딕", 13, "bold"))
            v.pack()
            self.exp_ui[key] = v

        r3 = tk.Frame(body, bg=PANEL)
        r3.pack(fill="x")
        self.label(r3, "목표").pack(side="left", padx=(0, 8))
        tvar = tk.StringVar(value=e["target"])
        tvar.trace_add("write", lambda *_: e.__setitem__("target", tvar.get()))
        tk.Entry(r3, textvariable=tvar, width=12, bg=CARD, fg=FG, insertbackground=FG,
                 relief="flat", font=FONT).pack(side="left", ipady=3)
        self.exp_ui["target"] = self.label(r3, "← 적으면 남은 양과 예상 시간이 나옵니다 (예: 120억)",
                                           font=FONT_S)
        self.exp_ui["target"].pack(side="left", padx=8)
        self.exp_ui["status"] = tk.Label(r3, text="", bg=PANEL, fg=DIM, font=FONT_S)
        self.exp_ui["status"].pack(side="right")

    def toggle_meter(self):
        self.cfg["meter_open"] = not self.cfg["meter_open"]
        self._apply_meter()

    def _apply_meter(self):
        if self.cfg["meter_open"]:
            if not self.collapsed:
                self.meter_wrap.pack(fill="x", padx=14, pady=(10, 0), before=self.bottom)
            self.meter_btn.config(text="미터 창 닫기")
        else:
            self.meter_wrap.pack_forget()
            self.meter_btn.config(text="미터 창 열기")

    def open_keypad(self):
        if self.keypad is not None:
            try:
                if self.keypad.winfo_exists():
                    self.keypad.lift()
                    return
            except Exception:
                pass
        self.keypad = KeypadWindow(self.root)

    def _pick_box(self, hint, cb):
        if ImageGrab is None:
            self.log("Pillow가 없어서 화면 영역을 읽을 수 없습니다.")
            return
        self.root.withdraw()

        def done(box):
            def finish():
                self.root.deiconify()
                if box is not None:
                    cb(box)
            self.root.after(300, finish)      # 반투명 덮개가 사라진 뒤에

        RegionPicker(self.root, done, hint)

    def pick_exp_region(self):
        self._pick_box("경험치 숫자 전체(예: 406억6186만)를 드래그로 감싸세요", self._set_exp_region)

    def _set_exp_region(self, box):
        self.cfg["exp"]["region"] = list(box)
        try:
            val, txt = self.exp_read_once()
        except Exception as e:
            self.log(f"숫자 영역 지정됨, 읽기 실패: {e}")
            return
        if val is None:
            self.log(f"숫자 영역 지정됨. 아직 못 읽었어요 (읽은 글자: '{txt}'). "
                     "숫자에 딱 맞게 다시 지정하거나 '숫자 학습'을 해 보세요.")
        else:
            self.log(f"숫자 영역 지정됨. 읽은 값: {fmt_kr(val)}")

    def exp_read_once(self):
        region = self.cfg["exp"]["region"]
        if not region or ImageGrab is None:
            return None, ""
        img = grab(region)
        txt = read_text(img, self.cfg["glyphs"])
        return parse_kr(txt), txt

    def learn_digits(self):
        reg = self.cfg["exp"]["region"]
        if not reg:
            self.log("먼저 '숫자 영역 지정'을 해 주세요.")
            return
        text = ask_text(self.root, "숫자 학습",
                        "지금 화면에 보이는 경험치 숫자를 그대로 적어 주세요.\n예)  406억6186만", "")
        if not text:
            return
        self.root.withdraw()

        def go():
            ok, n_seg, n_chr = False, 0, 0
            try:
                img = grab(reg)
                ok, n_seg, n_chr = learn_glyphs(img, text, self.cfg["glyphs"])
            except Exception as e:
                self.log(f"학습 실패: {e}")
            self.root.deiconify()
            if ok:
                try:
                    now_read = read_text(grab(reg), self.cfg["glyphs"])
                except Exception:
                    now_read = "?"
                self.log(f"숫자 학습 완료 ({n_chr}글자). 지금 읽은 값: {now_read}")
            else:
                self.log(f"글자 수가 맞지 않아요: 화면에서 {n_seg}글자 / 입력 {n_chr}글자. "
                         "영역을 숫자에 딱 맞게 다시 지정해 보세요.")

        self.root.after(300, go)

    def exp_toggle(self):
        now = time.time()
        if self.exp.running:
            self.exp.stop(now)
            self.exp_start_btn.config(text="시작", bg=YELLOW, fg="#2b1d00", activebackground=YELLOW)
            self.log("경험치 측정을 멈췄습니다.")
        else:
            if not self.cfg["exp"]["region"]:
                self.log("먼저 '숫자 영역 지정'을 해 주세요.")
                return
            self.exp.start(now)
            self.exp_start_btn.config(text="정지", bg=GREEN, fg="#08210f", activebackground=GREEN)
            self.log("경험치 측정을 시작했습니다.")
        self.show_exp()

    def exp_reset(self):
        was, cur = self.exp.running, self.exp.cur
        self.exp.reset()
        self.exp.cur = self.exp.last = cur
        if was:
            self.exp.start(time.time())
        self.log("경험치 미터를 초기화했습니다.")
        self.show_exp()

    def exp_loop(self):
        fails = 0
        last_map_check = 0.0
        last_map = None
        while self.alive:
            time.sleep(1.0)
            if not self.cfg["meter_open"] or not self.cfg["exp"]["region"] or ImageGrab is None:
                continue
            try:
                val, txt = self.exp_read_once()
            except Exception:
                val, txt = None, ""
            now = time.time()
            if val is None:
                fails += 1
                if fails >= 3:
                    self.exp_status = "인식 실패 — '숫자 학습'으로 보정하세요"
            else:
                fails = 0
                self.exp_status = "읽는 중"
                self.exp.feed(now, val)

            if now - last_map_check > 2 and self.cfg["map_region"] and self.cfg["maps"]:
                last_map_check = now
                try:
                    h = ahash(grab(self.cfg["map_region"]))
                    best = min(((ham(h, k) / len(h), n) for n, v in self.cfg["maps"].items()
                                for k in v), default=(1.0, None))
                    if best[0] <= 0.15 and best[1] != last_map:
                        last_map = best[1]
                        self.ui(self.ground_var.set, best[1])
                        self.log(f"맵 인식: {best[1]}")
                except Exception:
                    pass
            self.ui(self.show_exp)

    def show_exp(self):
        e, ui, now = self.exp, self.exp_ui, time.time()
        if "cur" not in ui:
            return
        ui["cur"].config(text=fmt_kr(e.cur) if e.cur is not None else "--")
        ui["gain"].config(text="+" + fmt_kr(e.gained))
        ui["elapsed"].config(text=fmt_time(e.elapsed(now)))
        rate = e.rate_per_hour(now)
        ui["rate"].config(text=(fmt_kr(rate) + " /시") if rate is not None else "--")
        if e.running or e.gained:
            rec, _span = e.recent(now)
            ui["recent"].config(text=fmt_kr(rec))
        else:
            ui["recent"].config(text="--")

        t = parse_kr(self.cfg["exp"]["target"])
        if t:
            remain = max(0, t - e.gained)
            if remain == 0:
                ui["target"].config(text="목표 달성!", fg=GREEN)
            elif rate:
                ui["target"].config(text=f"남은 양 {fmt_kr(remain)} · 예상 {fmt_dur(remain * 3600 / rate)}",
                                    fg=FG)
            else:
                ui["target"].config(text=f"남은 양 {fmt_kr(remain)} · 예상 시간 계산 중", fg=FG)
        else:
            ui["target"].config(text="← 적으면 남은 양과 예상 시간이 나옵니다 (예: 120억)", fg=DIM)

        if not self.cfg["exp"]["region"]:
            ui["status"].config(text="숫자 영역을 먼저 지정하세요", fg=DIM)
        elif not e.running:
            ui["status"].config(text="멈춰 있음 — '시작'을 누르면 잡습니다.", fg=DIM)
        else:
            ui["status"].config(text=self.exp_status,
                                fg=GREEN if self.exp_status == "읽는 중" else YELLOW)

    # ---- 사냥터 / 기록
    def _records_path(self):
        return os.path.join(app_dir(), "records.json")

    def load_records(self):
        try:
            with open(self._records_path(), encoding="utf-8") as f:
                data = json.load(f)
            return data if isinstance(data, list) else []
        except Exception:
            return []

    def save_records(self, data):
        try:
            with open(self._records_path(), "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=1)
        except Exception as e:
            self.log(f"기록 저장 실패: {e}")

    def save_record(self):
        e, now = self.exp, time.time()
        el = e.elapsed(now)
        if el < 5 or e.gained <= 0:
            self.log("기록할 내용이 없습니다. (측정 시간이 짧거나 얻은 경험치가 없어요)")
            return
        ground = (self.cfg["exp"]["ground"] or "").strip() or "이름 없음"
        rec = {"ground": ground, "when": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
               "seconds": int(el), "gained": int(e.gained), "per_hour": int(e.gained * 3600 / el)}
        data = self.load_records()
        data.append(rec)
        self.save_records(data)
        self.log(f"기록 저장: {ground} · {fmt_time(el)} · +{fmt_kr(e.gained)} "
                 f"(시간당 {fmt_kr(rec['per_hour'])})")

    def show_records(self):
        data = self.load_records()
        lines = []
        if not data:
            lines.append("아직 기록이 없습니다. 측정 후 '기록'을 눌러 저장하세요.")
        else:
            by = {}
            for r in data:
                by.setdefault(r["ground"], []).append(r)
            lines.append("[사냥터별 요약]")
            for g, rs in sorted(by.items()):
                tot_g = sum(r["gained"] for r in rs)
                tot_s = sum(r["seconds"] for r in rs)
                avg = tot_g * 3600 / tot_s if tot_s else 0
                best = max(r["per_hour"] for r in rs)
                lines.append(f"{g} : {len(rs)}회 · 평균 시간당 {fmt_kr(avg)} · 최고 {fmt_kr(best)}")
            lines += ["", "[최근 기록 20개]"]
            for r in reversed(data[-20:]):
                lines.append(f"{r['when']}  {r['ground']}  {fmt_time(r['seconds'])}  "
                             f"+{fmt_kr(r['gained'])}  (시간당 {fmt_kr(r['per_hour'])})")
        top = tk.Toplevel(self.root)
        top.title("기록 보기")
        top.configure(bg=BG)
        txt = tk.Text(top, width=78, height=24, bg=PANEL, fg=FG, relief="flat", font=FONT, wrap="word")
        txt.pack(padx=10, pady=10)
        txt.insert("1.0", "\n".join(lines))
        txt.config(state="disabled")

    def pick_ground(self):
        names = sorted({r["ground"] for r in self.load_records()} | set(self.cfg["maps"].keys()))
        if not names:
            self.log("저장된 사냥터가 없습니다. 이름을 적고 '기록'을 눌러 보세요.")
            return
        menu = tk.Menu(self.root, tearoff=0)
        for n in names:
            menu.add_command(label=n, command=lambda n=n: self.ground_var.set(n))
        menu.tk_popup(self.root.winfo_pointerx(), self.root.winfo_pointery())

    # ---- 맵 이름 (화면 위쪽 맵 이름 글자를 알아봄)
    def set_map_name(self):
        if not self.cfg["map_region"]:
            self._pick_box("화면 위쪽의 '맵 이름'(예: 부여성) 글자 부분을 드래그로 감싸세요",
                           self._first_map_region)
        else:
            self._register_map()

    def _first_map_region(self, box):
        self.cfg["map_region"] = list(box)
        self._register_map()

    def repick_map_region(self):
        self._pick_box("화면 위쪽의 '맵 이름' 글자 부분을 드래그로 감싸세요",
                       lambda box: (self.cfg.__setitem__("map_region", list(box)),
                                    self.log("맵 영역을 다시 지정했습니다. 맵마다 '맵 이름 지정'을 다시 해 주세요.")))

    def _register_map(self):
        name = ask_text(self.root, "맵 이름 지정", "지금 이 맵의 사냥터 이름을 적어 주세요.",
                        self.ground_var.get())
        if not name:
            return
        self.root.withdraw()

        def go():
            try:
                h = ahash(grab(self.cfg["map_region"]))
                lst = self.cfg["maps"].setdefault(name, [])
                if h not in lst:
                    lst.append(h)
                    del lst[:-5]
                self.ground_var.set(name)
                self.log(f"맵 이름 등록: {name} (이제 이 맵이 보이면 사냥터가 자동으로 바뀝니다)")
            except Exception as e:
                self.log(f"맵 이름 등록 실패: {e}")
            self.root.deiconify()

        self.root.after(300, go)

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

        outer, body = self.card(parent, "걸 키", "눌러서 변경 · × 로 삭제")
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

        outer, body = self.card(parent, "로그")
        outer.pack(fill="x")
        self.log_text = tk.Text(body, height=8, width=44, bg="#14161c", fg=FG, relief="flat",
                                font=("Consolas", 9), wrap="word", state="disabled")
        self.log_text.pack(fill="x")
        self.button(body, "로그 복사", self.copy_log).pack(anchor="e", pady=(6, 0))

    def rebuild_lockkeys(self):
        for w in self.lock_frame.winfo_children():
            w.destroy()
        keys = self.cfg["lock_keys"]
        col = row = 0
        for idx, vk in enumerate(keys):
            cell = tk.Frame(self.lock_frame, bg=CARD)
            cell.grid(row=row, column=col, padx=3, pady=3, sticky="ew")
            tk.Button(cell, text=key_name(vk), command=lambda i=idx: self.replace_lockkey(i),
                      relief="flat", bd=0, font=FONT_B, bg=CARD, fg=FG, activebackground=CARD,
                      padx=8, pady=4, cursor="hand2").pack(side="left")
            tk.Button(cell, text="×", command=lambda i=idx: self.remove_lockkey(i),
                      relief="flat", bd=0, font=FONT, bg=CARD, fg=DIM, activebackground=CARD,
                      cursor="hand2").pack(side="left", padx=(0, 4))
            col += 1
            if col == 3:
                col, row = 0, row + 1
        add = tk.Button(self.lock_frame, text="+ 키 추가", command=self.add_lockkey, relief="flat",
                        bd=0, font=FONT, bg=PANEL, fg=DIM, activebackground=PANEL, pady=4,
                        cursor="hand2", highlightthickness=1, highlightbackground=CARD)
        add.grid(row=row, column=col, padx=3, pady=3, sticky="ew")

    def add_lockkey(self):
        def done(b):
            if b["vk"] not in self.cfg["lock_keys"]:
                self.cfg["lock_keys"].append(b["vk"])
            self.rebuild_lockkeys()
        self.begin_capture(done, self.rebuild_lockkeys, False, True)
        self.log("추가할 넘패드 키를 누르세요. (취소: Esc)")

    def replace_lockkey(self, idx):
        def done(b):
            self.cfg["lock_keys"][idx] = b["vk"]
            self.rebuild_lockkeys()
        self.begin_capture(done, self.rebuild_lockkeys, False, True)
        self.log("바꿀 넘패드 키를 누르세요. (취소: Esc)")

    def remove_lockkey(self, idx):
        self.cfg["lock_keys"].pop(idx)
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
        outer, body = self.card(parent, "체력·마력", "막대를 읽어 키 누르기")
        outer.pack(fill="x")
        r = tk.Frame(body, bg=PANEL)
        r.pack(fill="x", pady=(0, 6))
        self.label(r, "켜고 끄는 키").pack(side="left", padx=(0, 8))
        self.chip(r, lambda: c["monitor_toggle"], self.setter_for(c, "monitor_toggle"),
                  clearable=True).pack(side="left")

        self._build_rule(body, "hp", "체력이 낮으면 (자힐)", RED, "막대 지정", True)
        self._build_rule(body, "mp", "마력이 낮으면 (공력증강)", BLUE, "막대 지정", True)
        self._build_rule(body, "dark", "어두워지면 (시력회복)", "#b58cff", "그림 칸 지정", False)

        self.mon_run_btn = self.button(body, "", self.toggle_monitor)
        self.mon_run_btn.pack(fill="x", pady=(8, 0), ipady=4)
        tk.Label(parent, bg=BG, fg=DIM, font=FONT_S, justify="left", wraplength=330,
                 text="막대는 가득 찼을 때, 그림 칸은 채팅·소지품 칸을 빼고 지정하세요.\n"
                      "게임 창이 맨 앞일 때만 누릅니다 (마력 → 체력 → 시력 순).\n"
                      "게임 창을 옮기거나 해상도를 바꾸면 다시 지정해야 합니다."
                 ).pack(anchor="w", pady=(8, 0))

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
        self.chip(l2, lambda: r["key"], self.setter_for(r, "key"), mods=True, style="dark",
                  clearable=True).pack(side="right")

        l3 = tk.Frame(inner, bg=PANEL)
        l3.pack(fill="x")
        self.entry(l3, r, "thr", int, 4).pack(side="left")
        self.label(l3, "% 아래면 누르고," if is_bar else "% 넘게 검으면,", font=FONT_S
                   ).pack(side="left", padx=4)
        self.entry(l3, r, "interval", float, 4).pack(side="left")
        self.label(l3, "초 간격", font=FONT_S).pack(side="left", padx=4)
        self.button(l3, "키 시험", lambda: self.run_async(self.test_key, r["key"])
                    ).pack(side="right")

        status = tk.Label(inner, text="감시 꺼짐 — 켜면 동작합니다", bg=PANEL, fg=DIM,
                          font=FONT_S, anchor="w")
        status.pack(fill="x", pady=(4, 0))
        self.meter[kind] = (meter, status)

    def show_meters(self, texts):
        for kind, (meter, status) in self.meter.items():
            if not self.mon_on:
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
                        r["ref"] = list(dominant_color(img))
                        self.log(f"{kind} 막대 지정: 영역 {tuple(box)}, 기준 색 {tuple(r['ref'])}")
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
