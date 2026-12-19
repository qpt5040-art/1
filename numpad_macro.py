"""
넘버패드 키보드 매크로 (Windows)

설치:  pip install pynput
실행:  python numpad_macro.py

[기능]
- 매크로를 여러 개 만들 수 있고(탭), 매크로마다 F1~F12 단축키를 따로 지정합니다.
  단축키를 누르면 시작, 다시 누르면 정지. 다른 매크로 단축키를 누르면
  실행 중이던 매크로는 멈추고 새 매크로가 시작됩니다.
- 매크로는 '단계' 목록입니다. 단계마다
    키 / 동작 / 연속 횟수 / 대기시간(ms) 을 정합니다.
    동작:  누르기      = 눌렀다 바로 뗌 (연속 횟수만큼 반복)
           누른 채 유지 = 키를 누른 상태로 둠 (뗄 때까지 계속 눌림)
           떼기        = 눌러둔 키를 뗌
  한 바퀴가 끝나면(또는 정지하면) 아직 눌려 있는 키는 자동으로 모두 뗍니다.
- Num Lock도 일반 키처럼 단계에 넣을 수 있고, 버튼/단축키로 따로 켜고 끌 수도 있습니다.

[동작 종류]
    누르기         = 눌렀다 바로 뗌 (연속 횟수만큼, 매번 '대기'를 둠)
    누른 채 유지   = 누른 상태로 두고 '대기' 후 다음 단계로
    떼기           = 눌러둔 키를 뗌
    시간만큼 누름  = 키를 누르고 '대기/누름(ms)' 동안 유지했다가 떼고 바로 다음 단계
                     (예: → 키를 800ms 동안 눌러 이동)
  '주기(바퀴)' = N바퀴에 한 번만 실행 (1이면 매 바퀴). 버프/회복처럼 가끔 쓰는 키용.

[시작 전 정리]
- 넘락 매크로는 끝나면 NumLock이 '꺼진' 상태로 남고, 게임은 5~8이 눌려 있다고 기억합니다.
  그 상태에서 다시 실행하면 넘패드 키가 방향키로 동작해 캐릭터가 움직입니다.
- '시작 전 정리'를 켜면 매번 시작할 때 NumLock을 켜고 이 매크로의 키를 먼저 떼서
  (알트탭으로 풀던 것과 같은 효과) 항상 같은 상태에서 시작합니다.
  이 옵션을 켠 매크로는 첫 단계에 Num Lock 누르기를 넣지 마세요.

[넘락 원리]
- 넘패드 키를 누른 채 NumLock을 눌러 끄면, 키를 뗄 때 윈도우가 '숫자키 뗌'이 아니라
  '방향키 뗌'으로 처리해서 게임은 그 키가 계속 눌린 걸로 압니다.
- 그래서 순서가  (넘패드 키 누름) -> (NumLock 누름) -> (넘패드 키 뗌)  이어야 하고,
  키를 뗄 때도 실제 키보드처럼 스캔코드로 보내야 합니다. ('게임 호환 모드')
- 풀려면 NumLock을 다시 눌러 켜고, 해당 키를 한 번 누르거나 '모두 떼기'를 쓰세요.

[설정 저장]
- 창을 닫을 때, 매크로를 시작할 때, '설정 저장' 버튼을 누를 때 자동으로 저장되고
  다음 실행 때 그대로 불러옵니다.  (저장 위치: %APPDATA%\\NumpadMacro\\settings.json)

[예시]  매크로 1 (F5):  5, 6, 7, 8 누른 채 유지 -> Num Lock 누르기 -> (자동으로 5~8 뗌)
        매크로 2 (F6):  Num Lock -> Num 4 -> Num Lock
"""

import ctypes
import json
import os
import re
import threading
import tkinter as tk
from tkinter import ttk, messagebox

from pynput import keyboard
from pynput.keyboard import Controller, Key, KeyCode

VK_NUMLOCK = 0x90

KEY_MAP = {
    "Num Lock": VK_NUMLOCK,
    "Num 0": 0x60, "Num 1": 0x61, "Num 2": 0x62, "Num 3": 0x63,
    "Num 4": 0x64, "Num 5": 0x65, "Num 6": 0x66, "Num 7": 0x67,
    "Num 8": 0x68, "Num 9": 0x69,
    "Num +": 0x6B, "Num -": 0x6D, "Num *": 0x6A, "Num /": 0x6F,
    "Num .": 0x6E,
}

# ---- 게임용 일반 키 (방향키, 스페이스, 글자, 윗줄 숫자 등) ----
EXTRA_SCAN = {}   # vk -> (스캔코드, 확장키 여부)


def _add_key(name, vk, scan, ext=False):
    KEY_MAP[name] = vk
    EXTRA_SCAN[vk] = (scan, ext)


_add_key("↑ 위", 0x26, 0x48, True)
_add_key("↓ 아래", 0x28, 0x50, True)
_add_key("← 왼쪽", 0x25, 0x4B, True)
_add_key("→ 오른쪽", 0x27, 0x4D, True)
_add_key("Space", 0x20, 0x39)
_add_key("Enter", 0x0D, 0x1C)
_add_key("Esc", 0x1B, 0x01)
_add_key("Tab", 0x09, 0x0F)
_add_key("Shift", 0x10, 0x2A)
_add_key("Ctrl", 0x11, 0x1D)
_add_key("Alt", 0x12, 0x38)
_add_key("Backspace", 0x08, 0x0E)
_add_key(", (쉼표)", 0xBC, 0x33)
_add_key(". (마침표)", 0xBE, 0x34)
_add_key("Home", 0x24, 0x47, True)
_add_key("End", 0x23, 0x4F, True)
_add_key("PgUp", 0x21, 0x49, True)
_add_key("PgDn", 0x22, 0x51, True)
_add_key("Insert", 0x2D, 0x52, True)
_add_key("Delete", 0x2E, 0x53, True)
for _i, _ch in enumerate("1234567890"):
    _add_key(f"윗줄 {_ch}", 0x30 + int(_ch), 0x02 + _i)
for _row, _start in (("QWERTYUIOP", 0x10), ("ASDFGHJKL", 0x1E), ("ZXCVBNM", 0x2C)):
    for _i, _ch in enumerate(_row):
        _add_key(_ch, ord(_ch), _start + _i)

KEY_NAMES = list(KEY_MAP.keys())

TAP, HOLD, RELEASE, HOLDFOR = "누르기", "누른 채 유지", "떼기", "시간만큼 누름"
ACTIONS = [TAP, HOLD, RELEASE, HOLDFOR]

F_KEYS = {f"F{i}": getattr(Key, f"f{i}") for i in range(1, 13)}
NONE_LABEL = "사용 안 함"


# ---------------- NumLock 제어 (Windows API) ----------------
def numlock_is_on() -> bool:
    try:
        return bool(ctypes.windll.user32.GetKeyState(VK_NUMLOCK) & 1)
    except Exception:
        return False


def numlock_event(up: bool):
    try:
        flags = 0x0001 | (0x0002 if up else 0)  # EXTENDEDKEY | KEYUP
        ctypes.windll.user32.keybd_event(VK_NUMLOCK, 0x45, flags, 0)
    except Exception:
        pass


def toggle_numlock():
    numlock_event(False)
    numlock_event(True)


# ---------------- 스캔코드 방식 키 입력 (실제 키보드와 같은 방식) ----------------
KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_SCANCODE = 0x0008

# 넘패드 가상키 -> (스캔코드, 확장키 여부)
SCAN = {
    0x60: (0x52, False), 0x61: (0x4F, False), 0x62: (0x50, False), 0x63: (0x51, False),
    0x64: (0x4B, False), 0x65: (0x4C, False), 0x66: (0x4D, False), 0x67: (0x47, False),
    0x68: (0x48, False), 0x69: (0x49, False),
    0x6E: (0x53, False), 0x6B: (0x4E, False), 0x6D: (0x4A, False),
    0x6A: (0x37, False), 0x6F: (0x35, True),
}

SCAN.update(EXTRA_SCAN)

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


def send_scan(vk, up):
    """넘패드 키를 '스캔코드'로 보냅니다. 넘락 상태에 따라 윈도우가 숫자키/방향키로
    해석하므로, 실제 키보드를 누르고 뗄 때와 똑같이 동작합니다. 성공하면 True."""
    info = SCAN.get(vk)
    if info is None:
        return False
    try:
        scan, ext = info
        flags = KEYEVENTF_SCANCODE
        if ext:
            flags |= KEYEVENTF_EXTENDEDKEY
        if up:
            flags |= KEYEVENTF_KEYUP
        inp = _INPUT()
        inp.type = 1  # INPUT_KEYBOARD
        inp.u.ki = _KEYBDINPUT(0, scan, flags, 0, None)
        return ctypes.windll.user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(inp)) == 1
    except Exception:
        return False


def settings_path():
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    folder = os.path.join(base, "NumpadMacro")
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, "settings.json")


def read_int(var, name, minimum=0):
    try:
        v = int(var.get())
        if v < minimum:
            raise ValueError
        return v
    except (ValueError, tk.TclError):
        raise ValueError(f"'{name}' 값이 올바르지 않습니다. ({minimum} 이상의 정수)")


# =====================================================================
#  매크로 하나(탭 하나)
# =====================================================================
class MacroPanel(ttk.Frame):
    def __init__(self, parent, name, hotkey, steps=None, options=None):
        super().__init__(parent)
        self.name = name

        self.hotkey_var = tk.StringVar(value=hotkey)
        self.loop_var = tk.StringVar(value="1")
        self.start_delay_var = tk.StringVar(value="500")
        self.hold_var = tk.StringVar(value="30")
        self.bulk_var = tk.StringVar(value="100")
        self.release_var = tk.BooleanVar(value=True)
        self.prep_var = tk.BooleanVar(value=False)

        if options:
            self.release_var.set(bool(options.get("release_end", True)))
            self.prep_var.set(bool(options.get("prep", False)))
            self.loop_var.set(str(options.get("loop", "1")))
            self.start_delay_var.set(str(options.get("start_delay", "500")))
            self.hold_var.set(str(options.get("hold", "30")))
            self.bulk_var.set(str(options.get("bulk", "100")))

        self.steps = []  # {"key","action","count","delay"} 각각 StringVar
        self._build()
        if steps is None:
            steps = [("Num 1", TAP, "1", "100")]
        for s in steps:
            self.add_step(*s)

    def to_dict(self):
        return {
            "name": self.name,
            "hotkey": self.hotkey_var.get(),
            "loop": self.loop_var.get(),
            "start_delay": self.start_delay_var.get(),
            "hold": self.hold_var.get(),
            "bulk": self.bulk_var.get(),
            "release_end": bool(self.release_var.get()),
            "prep": bool(self.prep_var.get()),
            "steps": [[st["key"].get(), st["action"].get(),
                       st["count"].get(), st["delay"].get(), st["every"].get()]
                      for st in self.steps],
        }

    def _build(self):
        pad = {"padx": 6, "pady": 3}

        top = ttk.Frame(self)
        top.pack(fill="x", padx=4, pady=(6, 2))

        ttk.Label(top, text="시작/정지 단축키").grid(row=0, column=0, **pad)
        ttk.Combobox(top, textvariable=self.hotkey_var, values=list(F_KEYS.keys()),
                     width=5, state="readonly").grid(row=0, column=1, **pad)
        ttk.Label(top, text="전체 반복 (0=무한)").grid(row=0, column=2, **pad)
        ttk.Entry(top, textvariable=self.loop_var, width=6).grid(row=0, column=3, **pad)

        ttk.Label(top, text="시작 전 대기(ms)").grid(row=1, column=0, **pad)
        ttk.Entry(top, textvariable=self.start_delay_var, width=7).grid(row=1, column=1, **pad)
        ttk.Label(top, text="'누르기' 유지(ms)").grid(row=1, column=2, **pad)
        ttk.Entry(top, textvariable=self.hold_var, width=6).grid(row=1, column=3, **pad)
        ttk.Checkbutton(top, text="한 바퀴 끝나면 눌린 키 떼기",
                        variable=self.release_var).grid(row=2, column=0, columnspan=4,
                                                        sticky="w", **pad)
        ttk.Checkbutton(top, text="시작 전 정리 (넘락 켜기 + 이 매크로의 키 먼저 떼기)",
                        variable=self.prep_var).grid(row=3, column=0, columnspan=4,
                                                     sticky="w", **pad)

        holder = ttk.Frame(self)
        holder.pack(fill="x", padx=4, pady=4)
        self.canvas = tk.Canvas(holder, height=200, width=660, highlightthickness=0)
        scroll = ttk.Scrollbar(holder, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=scroll.set)
        self.canvas.pack(side="left", fill="x", expand=True)
        scroll.pack(side="right", fill="y")

        self.inner = ttk.Frame(self.canvas)
        self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.inner.bind("<Configure>",
                        lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Enter>", lambda e: self.canvas.bind_all("<MouseWheel>", self._on_wheel))
        self.canvas.bind("<Leave>", lambda e: self.canvas.unbind_all("<MouseWheel>"))

        tools = ttk.Frame(self)
        tools.pack(fill="x", padx=4, pady=(0, 6))
        ttk.Button(tools, text="+ 단계 추가", command=lambda: self.add_step()).pack(side="left")
        ttk.Button(tools, text="단계 전체 삭제", command=self.clear_steps).pack(side="left", padx=4)
        ttk.Label(tools, text="  대기 일괄:").pack(side="left")
        ttk.Entry(tools, textvariable=self.bulk_var, width=6).pack(side="left", padx=2)
        ttk.Button(tools, text="적용", command=self._apply_bulk).pack(side="left")

    def _on_wheel(self, event):
        self.canvas.yview_scroll(int(-event.delta / 120), "units")

    # ---- 단계 편집 ----
    def add_step(self, key="Num 1", action=TAP, count="1", delay="100", every="1"):
        self.steps.append({
            "key": tk.StringVar(value=key),
            "action": tk.StringVar(value=action),
            "count": tk.StringVar(value=count),
            "delay": tk.StringVar(value=delay),
            "every": tk.StringVar(value=every),
        })
        self._render()
        self.after(50, lambda: self.canvas.yview_moveto(1.0))

    def clear_steps(self):
        self.steps.clear()
        self._render()

    def _move(self, idx, d):
        j = idx + d
        if 0 <= j < len(self.steps):
            self.steps[idx], self.steps[j] = self.steps[j], self.steps[idx]
            self._render()

    def _remove(self, idx):
        self.steps.pop(idx)
        self._render()

    def _apply_bulk(self):
        try:
            v = read_int(self.bulk_var, "대기 일괄")
        except ValueError as e:
            messagebox.showerror("오류", str(e))
            return
        for st in self.steps:
            st["delay"].set(str(v))

    def _render(self):
        for w in self.inner.winfo_children():
            w.destroy()

        heads = ["순서", "키", "동작", "연속 횟수", "대기/누름(ms)", "주기(바퀴)"]
        for c, t in enumerate(heads):
            ttk.Label(self.inner, text=t).grid(row=0, column=c, padx=4, pady=2)

        for idx, st in enumerate(self.steps):
            r = idx + 1
            ttk.Label(self.inner, text=str(r)).grid(row=r, column=0, padx=4)
            ttk.Combobox(self.inner, textvariable=st["key"], values=KEY_NAMES,
                         width=9, state="readonly").grid(row=r, column=1, padx=4, pady=1)

            act = ttk.Combobox(self.inner, textvariable=st["action"], values=ACTIONS,
                               width=11, state="readonly")
            act.grid(row=r, column=2, padx=4)

            spin = ttk.Spinbox(self.inner, from_=1, to=9999, textvariable=st["count"], width=6)
            spin.grid(row=r, column=3, padx=4)

            def sync(event=None, st=st, spin=spin):
                spin.configure(state="normal" if st["action"].get() == TAP else "disabled")

            act.bind("<<ComboboxSelected>>", sync)
            sync()

            ttk.Entry(self.inner, textvariable=st["delay"], width=9).grid(row=r, column=4, padx=4)
            ttk.Entry(self.inner, textvariable=st["every"], width=6).grid(row=r, column=5, padx=4)
            ttk.Button(self.inner, text="▲", width=3,
                       command=lambda i=idx: self._move(i, -1)).grid(row=r, column=6)
            ttk.Button(self.inner, text="▼", width=3,
                       command=lambda i=idx: self._move(i, 1)).grid(row=r, column=7)
            ttk.Button(self.inner, text="✕", width=3,
                       command=lambda i=idx: self._remove(i)).grid(row=r, column=8, padx=(0, 4))

    # ---- 실행용 데이터 수집 ----
    def collect(self):
        hold = read_int(self.hold_var, "'누르기' 유지")
        loops = read_int(self.loop_var, "전체 반복")
        start_delay = read_int(self.start_delay_var, "시작 전 대기")

        steps = []
        for i, st in enumerate(self.steps, start=1):
            vk = KEY_MAP[st["key"].get()]
            action = st["action"].get()
            count = read_int(st["count"], f"{i}번 연속 횟수", 1) if action == TAP else 1
            delay = read_int(st["delay"], f"{i}번 대기시간")
            every = read_int(st["every"], f"{i}번 실행 주기", 1)
            steps.append((vk, action, count, delay, every))

        if not steps:
            raise ValueError("단계를 하나 이상 추가하세요.")
        return (steps, hold, loops, start_delay,
                bool(self.release_var.get()), bool(self.prep_var.get()))


# =====================================================================
#  앱 전체
# =====================================================================
class MacroApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        root.title("넘버패드 매크로")
        root.resizable(False, False)

        self.controller = Controller()
        self.panels = []
        self.panel_counter = 0
        self.current = None  # 실행 중인 매크로 정보 dict

        # 리스너 스레드에서 tkinter 변수를 직접 읽지 않도록 복사본을 둔다
        self._hotkey_map = []       # [(Key, panel)]
        self._numlock_key = None
        self._down_keys = set()
        self._release_key = None
        self._scan_mode = True

        self._build_ui()

        # 저장된 설정이 있으면 불러오고, 없으면 예시 매크로 2개로 시작
        if not self.load_settings():
            self.add_panel(hotkey="F5", options={"prep": True}, steps=[
                ("Num 5", HOLD, "1", "50"),
                ("Num 6", HOLD, "1", "50"),
                ("Num 7", HOLD, "1", "50"),
                ("Num 8", HOLD, "1", "50"),
                ("Num Lock", TAP, "1", "100"),
            ])
            self.add_panel(hotkey="F6", options={"prep": True}, steps=[
                ("Num 4", HOLD, "1", "50"),
                ("Num Lock", TAP, "1", "100"),
            ])

        self.listener = keyboard.Listener(on_press=self._on_press, on_release=self._on_release)
        self.listener.daemon = True
        self.listener.start()

        self._refresh_numlock_status()
        root.protocol("WM_DELETE_WINDOW", self._on_close)

    # ---------------- UI ----------------
    def _build_ui(self):
        pad = {"padx": 8, "pady": 4}

        nl = ttk.LabelFrame(self.root, text="NumLock")
        nl.grid(row=0, column=0, sticky="ew", **pad)

        self.numlock_status_var = tk.StringVar(value="")
        self.numlock_label = tk.Label(nl, textvariable=self.numlock_status_var,
                                      font=("맑은 고딕", 10, "bold"), width=12)
        self.numlock_label.grid(row=0, column=0, **pad)
        ttk.Button(nl, text="켜기/끄기", command=self._on_numlock_click).grid(row=0, column=1, **pad)
        ttk.Label(nl, text="단축키").grid(row=0, column=2, **pad)
        self.numlock_hotkey_var = tk.StringVar(value=NONE_LABEL)
        ttk.Combobox(nl, textvariable=self.numlock_hotkey_var,
                     values=[NONE_LABEL] + list(F_KEYS.keys()),
                     width=8, state="readonly").grid(row=0, column=3, **pad)
        self.numlock_hotkey_var.trace_add("write", lambda *a: self._rebuild_hotkeys())

        ttk.Label(nl, text="눌린 키 정리").grid(row=1, column=0, **pad)
        ttk.Button(nl, text="모두 떼기", command=self.release_all).grid(row=1, column=1, **pad)
        ttk.Label(nl, text="단축키").grid(row=1, column=2, **pad)
        self.release_hotkey_var = tk.StringVar(value=NONE_LABEL)
        ttk.Combobox(nl, textvariable=self.release_hotkey_var,
                     values=[NONE_LABEL] + list(F_KEYS.keys()),
                     width=8, state="readonly").grid(row=1, column=3, **pad)
        self.release_hotkey_var.trace_add("write", lambda *a: self._rebuild_hotkeys())

        self.scan_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(nl, text="게임 호환 모드 (스캔코드 방식, 권장)",
                        variable=self.scan_var).grid(row=2, column=0, columnspan=4,
                                                     sticky="w", **pad)
        self.scan_var.trace_add("write", lambda *a: self._rebuild_hotkeys())

        mid = ttk.LabelFrame(self.root, text="매크로 (탭마다 단축키가 따로 있어요)")
        mid.grid(row=1, column=0, sticky="ew", **pad)

        self.notebook = ttk.Notebook(mid)
        self.notebook.pack(fill="x", padx=4, pady=4)

        btns = ttk.Frame(mid)
        btns.pack(fill="x", padx=4, pady=(0, 6))
        ttk.Button(btns, text="+ 매크로 추가", command=lambda: self.add_panel()).pack(side="left")
        ttk.Button(btns, text="현재 매크로 삭제", command=self.delete_panel).pack(side="left", padx=4)

        bottom = ttk.Frame(self.root)
        bottom.grid(row=2, column=0, sticky="ew", **pad)
        self.status_var = tk.StringVar(value="● 정지됨")
        self.status_label = tk.Label(bottom, textvariable=self.status_var, fg="gray",
                                     font=("맑은 고딕", 11, "bold"))
        self.status_label.pack(side="left", padx=8)
        self.saved_var = tk.StringVar(value="")
        tk.Label(bottom, textvariable=self.saved_var, fg="#1a7f1a").pack(side="left")
        ttk.Button(bottom, text="현재 탭 시작 / 정지",
                   command=lambda: self.toggle_panel(self._selected_panel())).pack(side="right", padx=4)
        ttk.Button(bottom, text="설정 저장", command=self._save_clicked).pack(side="right", padx=4)

    # ---------------- 매크로 탭 관리 ----------------
    def _free_hotkey(self):
        used = {p.hotkey_var.get() for p in self.panels}
        for n in list(range(5, 13)) + [1, 2, 3, 4]:
            if f"F{n}" not in used:
                return f"F{n}"
        return "F5"

    def add_panel(self, hotkey=None, steps=None, name=None, options=None):
        if name:
            m = re.search(r"(\d+)$", name)
            if m:
                self.panel_counter = max(self.panel_counter, int(m.group(1)))
        else:
            self.panel_counter += 1
            name = f"매크로 {self.panel_counter}"
        panel = MacroPanel(self.notebook, name, hotkey or self._free_hotkey(), steps, options)
        self.panels.append(panel)
        self.notebook.add(panel, text=self._tab_title(panel))
        self.notebook.select(panel)
        panel.hotkey_var.trace_add("write", lambda *a, p=panel: self._on_hotkey_changed(p))
        self._rebuild_hotkeys()

    def delete_panel(self):
        panel = self._selected_panel()
        if panel is None:
            return
        if len(self.panels) == 1:
            messagebox.showinfo("알림", "매크로는 최소 1개가 필요합니다.")
            return
        if self.current and self.current["panel"] is panel:
            self.stop()
        self.notebook.forget(panel)
        self.panels.remove(panel)
        panel.destroy()
        self._rebuild_hotkeys()

    def _selected_panel(self):
        try:
            return self.root.nametowidget(self.notebook.select())
        except Exception:
            return None

    def _tab_title(self, panel):
        return f"{panel.name} ({panel.hotkey_var.get()})"

    def _on_hotkey_changed(self, panel):
        self.notebook.tab(panel, text=self._tab_title(panel))
        self._rebuild_hotkeys()

    def _rebuild_hotkeys(self):
        self._hotkey_map = [(F_KEYS[p.hotkey_var.get()], p) for p in self.panels
                            if p.hotkey_var.get() in F_KEYS]
        self._numlock_key = F_KEYS.get(self.numlock_hotkey_var.get())
        self._release_key = F_KEYS.get(self.release_hotkey_var.get())
        self._scan_mode = bool(self.scan_var.get())

    # ---------------- 설정 저장 / 불러오기 ----------------
    def save_settings(self):
        try:
            sel = self._selected_panel()
            data = {
                "numlock_hotkey": self.numlock_hotkey_var.get(),
                "release_hotkey": self.release_hotkey_var.get(),
                "scan_mode": bool(self.scan_var.get()),
                "selected": self.panels.index(sel) if sel in self.panels else 0,
                "macros": [p.to_dict() for p in self.panels],
            }
            with open(settings_path(), "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            return True
        except Exception:
            return False

    def load_settings(self):
        try:
            with open(settings_path(), encoding="utf-8") as f:
                data = json.load(f)

            nl = data.get("numlock_hotkey", NONE_LABEL)
            if nl == NONE_LABEL or nl in F_KEYS:
                self.numlock_hotkey_var.set(nl)

            rl = data.get("release_hotkey", NONE_LABEL)
            if rl == NONE_LABEL or rl in F_KEYS:
                self.release_hotkey_var.set(rl)
            self.scan_var.set(bool(data.get("scan_mode", True)))

            for m in data.get("macros", []):
                steps = [tuple(s) for s in m.get("steps", [])
                         if len(s) in (4, 5) and s[0] in KEY_MAP and s[1] in ACTIONS]
                hk = m.get("hotkey")
                self.add_panel(hotkey=hk if hk in F_KEYS else None, steps=steps,
                               name=m.get("name"), options=m)

            sel = data.get("selected", 0)
            if isinstance(sel, int) and 0 <= sel < len(self.panels):
                self.notebook.select(self.panels[sel])
        except Exception:
            pass
        return len(self.panels) > 0

    def _save_clicked(self):
        ok = self.save_settings()
        self.saved_var.set("✔ 저장됨" if ok else "저장 실패")
        self.root.after(2000, lambda: self.saved_var.set(""))

    # ---------------- NumLock ----------------
    def _on_numlock_click(self):
        toggle_numlock()
        self.root.after(100, self._refresh_numlock_status)

    def _refresh_numlock_status(self):
        if numlock_is_on():
            self.numlock_status_var.set("● 켜짐")
            self.numlock_label.config(fg="green")
        else:
            self.numlock_status_var.set("● 꺼짐")
            self.numlock_label.config(fg="gray")
        self.root.after(500, self._refresh_numlock_status)

    # ---------------- 전역 단축키 ----------------
    def _on_press(self, key):
        if key in self._down_keys:      # 키 반복 입력 무시 (꾹 눌러도 한 번만)
            return
        self._down_keys.add(key)

        for hk, panel in self._hotkey_map:
            if key == hk:
                self.root.after(0, lambda p=panel: self.toggle_panel(p))
                return

        if self._numlock_key is not None and key == self._numlock_key:
            toggle_numlock()

        if self._release_key is not None and key == self._release_key:
            self.root.after(0, self.release_all)

    def _on_release(self, key):
        self._down_keys.discard(key)

    # ---------------- 실행 제어 ----------------
    def toggle_panel(self, panel):
        if panel is None or panel not in self.panels:
            return

        if self.current and self.current["panel"] is panel:
            self.stop()
            return

        try:
            params = panel.collect()
        except ValueError as e:
            messagebox.showerror("입력 오류", f"[{panel.name}] {e}")
            return

        self.save_settings()            # 실행할 때마다 현재 설정을 자동 저장

        if self.current:                # 다른 매크로가 돌고 있으면 먼저 멈춤
            self.stop(wait=True)

        run = {"panel": panel, "event": threading.Event(), "thread": None}
        run["thread"] = threading.Thread(target=self._run, args=(run, *params), daemon=True)
        self.current = run
        self._set_status(panel)
        run["thread"].start()

    def stop(self, wait=False):
        run = self.current
        if not run:
            return
        run["event"].set()
        if wait and run["thread"] is not None:
            run["thread"].join(timeout=1.0)
        self.current = None
        self._set_status(None)

    def _set_status(self, panel):
        if panel is not None:
            self.status_var.set(f"● 실행 중: {panel.name}")
            self.status_label.config(fg="green")
        else:
            self.status_var.set("● 정지됨")
            self.status_label.config(fg="gray")

    # ---------------- 키 입력 ----------------
    def _key_down(self, vk):
        if vk == VK_NUMLOCK:
            numlock_event(False)
        elif not (self._scan_mode and send_scan(vk, False)):
            self.controller.press(KeyCode.from_vk(vk))

    def _key_up(self, vk):
        if vk == VK_NUMLOCK:
            numlock_event(True)
        elif not (self._scan_mode and send_scan(vk, True)):
            self.controller.release(KeyCode.from_vk(vk))

    def _force_up(self, vk):
        """게임에 '눌린 채'로 남아 있을 수 있는 키를 확실히 뗍니다. (스캔코드 + 가상키 둘 다)"""
        try:
            self.controller.release(KeyCode.from_vk(vk))
        except Exception:
            pass
        send_scan(vk, True)

    def release_all(self):
        """넘락으로 눌려 있는 상태를 포함해, 넘패드 키를 전부 떼는 신호를 보냅니다."""
        vks = {vk for name, vk in KEY_MAP.items() if name.startswith("Num ")}
        for panel in self.panels:
            for st in panel.steps:
                vks.add(KEY_MAP.get(st["key"].get(), 0))
        vks.discard(VK_NUMLOCK)
        vks.discard(0)
        for vk in vks:
            self._force_up(vk)
        self.saved_var.set("✔ 모두 뗌")
        self.root.after(2000, lambda: self.saved_var.set(""))

    def _run(self, run, steps, hold_ms, loops, start_delay_ms, release_end=True, prep=False):
        stop = run["event"]
        wait = stop.wait
        held = set()   # 지금 눌려 있는 키

        try:
            if wait(start_delay_ms / 1000):
                return

            rounds = 0
            used = {st[0] for st in steps if st[0] != VK_NUMLOCK}
            while not stop.is_set():
                if prep:
                    # 이전 실행이 넘락을 꺼둔 채 끝났을 수 있으므로 먼저 켜고,
                    # 게임에 남아 있는 '눌린 키' 상태를 풀어준 뒤 시작
                    if not numlock_is_on():
                        toggle_numlock()
                        wait(0.15)
                    for v in used:
                        self._force_up(v)
                    if wait(0.1):
                        break

                for vk, action, count, delay_ms, every in steps:
                    if stop.is_set():
                        break
                    if every > 1 and rounds % every != 0:
                        continue            # 이번 바퀴에는 건너뜀

                    if action == TAP:
                        for _ in range(count):
                            if stop.is_set():
                                break
                            self._key_down(vk)
                            wait(hold_ms / 1000)
                            self._key_up(vk)
                            if wait(delay_ms / 1000):
                                break

                    elif action == HOLD:
                        if vk not in held:
                            self._key_down(vk)
                            held.add(vk)
                        wait(delay_ms / 1000)

                    elif action == HOLDFOR:
                        self._key_down(vk)
                        wait(delay_ms / 1000)       # 이 시간 동안 누르고 있다가
                        self._key_up(vk)            # 떼고 바로 다음 단계로

                    else:  # RELEASE
                        if vk in held:
                            self._key_up(vk)
                            held.discard(vk)
                        wait(delay_ms / 1000)

                # 한 바퀴 끝: 설정에 따라 아직 눌린 키를 뗌
                if release_end:
                    for vk in list(held):
                        self._key_up(vk)
                held.clear()

                rounds += 1
                if loops and rounds >= loops:
                    break
                if wait(0.005):
                    break
        finally:
            if release_end:             # 정지/오류 시에도 키가 눌린 채 남지 않게
                for vk in list(held):
                    self._key_up(vk)
            if not stop.is_set():
                self.root.after(0, lambda: self._on_finished(run))

    def _on_finished(self, run):
        if self.current is run:
            self.current = None
            self._set_status(None)

    def _on_close(self):
        self.save_settings()
        self.stop(wait=True)
        self.listener.stop()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    MacroApp(root)
    root.mainloop()
