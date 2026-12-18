"""
손목 도우미 통합 실행기 (Windows)

exe 하나로 두 프로그램을 골라서 엽니다. (둘 다 함께 켜도 됩니다)
  - 넘버패드 매크로 : 탭마다 단축키가 있는 키 순서 매크로 / 넘락 / 사냥 루트
  - 손목 보호 도우미 : 넘락 걸기·풀기 / 버프 / 체력·마력 감시 / 소환 / 경험치 미터기 / 화면 키패드

numpad_macro.py, wrist_helper.py 와 같은 폴더에 두고 이 파일을 빌드하면
세 파일이 하나의 exe 안에 들어갑니다.
"""

import tkinter as tk
from tkinter import messagebox

import numpad_macro
import wrist_helper

BG = wrist_helper.BG
PANEL = wrist_helper.PANEL
CARD = wrist_helper.CARD
FG = wrist_helper.FG
DIM = wrist_helper.DIM
BLUE = wrist_helper.BLUE
FONT = wrist_helper.FONT
FONT_B = wrist_helper.FONT_B
FONT_S = wrist_helper.FONT_S
FONT_T = wrist_helper.FONT_T


class Launcher:
    def __init__(self, root):
        self.root = root
        root.title("손목 도우미")
        root.configure(bg=BG)
        root.resizable(False, False)
        self.opened = {}      # 이름 -> (창, 앱)

        tk.Label(root, text="손목 도우미", bg=BG, fg=FG, font=FONT_T).pack(padx=24, pady=(18, 2))
        tk.Label(root, text="쓸 프로그램을 골라 주세요. 둘 다 함께 켜도 됩니다.",
                 bg=BG, fg=DIM, font=FONT_S).pack(padx=24, pady=(0, 12))

        self._card("넘버패드 매크로",
                   "탭마다 단축키가 있는 키 순서 매크로 · 넘락 · 사냥 루트 · 주기 실행",
                   lambda: self.open_app("macro", numpad_macro.MacroApp))
        self._card("손목 보호 도우미",
                   "넘락 걸기/풀기 · 버프 · 체력·마력 감시 · 소환 · 경험치 미터기 · 화면 키패드",
                   lambda: self.open_app("helper", wrist_helper.App))

        tk.Label(root, text="두 프로그램의 설정은 따로 저장됩니다.\n"
                            "같은 단축키(F5 등)를 두 곳에 지정하면 둘 다 반응하니 겹치지 않게 해 주세요.",
                 bg=BG, fg=DIM, font=FONT_S, justify="left").pack(padx=24, pady=(10, 16), anchor="w")

        root.protocol("WM_DELETE_WINDOW", self.quit_all)

    def _card(self, title, desc, cmd):
        box = tk.Frame(self.root, bg=PANEL, padx=14, pady=10)
        box.pack(fill="x", padx=20, pady=6)
        tk.Label(box, text=title, bg=PANEL, fg=FG, font=FONT_B).pack(anchor="w")
        tk.Label(box, text=desc, bg=PANEL, fg=DIM, font=FONT_S, wraplength=360,
                 justify="left").pack(anchor="w", pady=(2, 8))
        tk.Button(box, text="열기", command=cmd, bg=BLUE, fg="#04142b", activebackground=BLUE,
                  relief="flat", bd=0, font=FONT_B, padx=18, pady=4, cursor="hand2"
                  ).pack(anchor="e")

    def open_app(self, key, factory):
        item = self.opened.get(key)
        if item is not None:
            try:
                if item[0].winfo_exists():
                    item[0].deiconify()
                    item[0].lift()
                    return
            except Exception:
                pass
        top = tk.Toplevel(self.root)
        try:
            app = factory(top)
        except Exception as e:
            try:
                top.destroy()
            except Exception:
                pass
            messagebox.showerror("열 수 없습니다", f"{e}")
            return
        self.opened[key] = (top, app)

    def quit_all(self):
        for top, app in list(self.opened.values()):
            try:
                if top.winfo_exists():
                    app._on_close()      # 각 프로그램이 설정을 저장하고 정리합니다
            except Exception:
                pass
        self.root.destroy()


def main():
    wrist_helper.enable_dpi_awareness()
    root = tk.Tk()
    Launcher(root)
    root.mainloop()


if __name__ == "__main__":
    main()
