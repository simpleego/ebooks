"""이북 제작 프로그램 (PDF -> 웹 플립북) - 화면(UI) 부분."""
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import traceback
import webbrowser
import tkinter as tk
from tkinter import colorchooser, filedialog, messagebox, ttk

import builder

APP_NAME = "이북 제작 프로그램"
VERSION = "1.1"
WIDTHS = ["1200", "1600", "1800", "2400"]


def settings_path():
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    d = os.path.join(base, "EbookMaker")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, "settings.json")


def load_settings():
    try:
        with open(settings_path(), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_settings(data):
    try:
        with open(settings_path(), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def open_folder(path):
    if sys.platform.startswith("win"):
        os.startfile(path)  # noqa
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])


class TocDialog(tk.Toplevel):
    """목차 항목(제목, 페이지) 입력 창."""

    def __init__(self, parent, title="", page=1, max_page=9999, heading="목차 항목"):
        super().__init__(parent)
        self.title(heading)
        self.resizable(False, False)
        self.transient(parent)
        self.result = None
        self.max_page = max_page
        frm = ttk.Frame(self, padding=12)
        frm.pack(fill="both", expand=True)
        ttk.Label(frm, text="제목").grid(row=0, column=0, sticky="w", pady=4)
        self.v_title = tk.StringVar(value=title)
        e = ttk.Entry(frm, textvariable=self.v_title, width=40)
        e.grid(row=0, column=1, pady=4)
        ttk.Label(frm, text="페이지").grid(row=1, column=0, sticky="w", pady=4)
        self.v_page = tk.StringVar(value=str(page))
        ttk.Spinbox(frm, from_=1, to=max_page, textvariable=self.v_page, width=8).grid(row=1, column=1, sticky="w", pady=4)
        btns = ttk.Frame(frm)
        btns.grid(row=2, column=0, columnspan=2, pady=(10, 0), sticky="e")
        ttk.Button(btns, text="확인", command=self.ok).pack(side="left", padx=4)
        ttk.Button(btns, text="취소", command=self.destroy).pack(side="left")
        self.bind("<Return>", lambda e: self.ok())
        self.bind("<Escape>", lambda e: self.destroy())
        e.focus_set()
        e.select_range(0, "end")
        self.grab_set()
        self.wait_window()

    def ok(self):
        t = self.v_title.get().strip()
        try:
            p = int(self.v_page.get())
        except ValueError:
            p = 0
        if not t:
            messagebox.showwarning(APP_NAME, "제목을 입력하세요.", parent=self)
            return
        if not 1 <= p <= self.max_page:
            messagebox.showwarning(APP_NAME, "페이지는 1~%d 사이로 입력하세요." % self.max_page, parent=self)
            return
        self.result = (t, p)
        self.destroy()


DEFAULT_BG = "#2d4258"   # 기본 뷰어 배경(남색 계열)
DEFAULT_SPINE = 21       # 기본 가운데 음영 진하기(%)
SOUND_TYPES = [("소리 파일", "*.mp3 *.wav *.ogg *.m4a"), ("모든 파일", "*.*")]


def play_sound_file(path):
    """미리듣기 (Windows: mp3/wav 모두 재생)."""
    if not path or not os.path.isfile(path):
        return False
    if sys.platform.startswith("win"):
        import ctypes
        mci = ctypes.windll.winmm.mciSendStringW
        mci("close ebm_snd", None, 0, None)
        if mci('open "%s" alias ebm_snd' % path, None, 0, None) != 0:
            return False
        mci("play ebm_snd", None, 0, None)
        return True
    return False


def _mix(hex_color, amt):
    """색을 밝게(amt>0) 또는 어둡게(amt<0)."""
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    f = (lambda v: v + (255 - v) * amt) if amt >= 0 else (lambda v: v * (1 + amt))
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(f(v)))) for v in (r, g, b))


class SettingsDialog(tk.Toplevel):
    """환경설정: 배경색, 넘김 소리, 가운데 음영 진하기."""

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        s = app.settings
        self.title("환경설정")
        self.resizable(False, False)
        self.transient(app)
        self.v_bg = tk.StringVar(value=s.get("bg_color") or DEFAULT_BG)
        self.v_bgstyle = tk.StringVar(value=s.get("bg_style", "gradient"))
        self.v_sndmode = tk.StringVar(value=s.get("sound_mode", "synth"))
        self.v_sndfile = tk.StringVar(value=s.get("sound_file", ""))
        self.v_spine = tk.IntVar(value=int(s.get("spine_shadow", DEFAULT_SPINE)))

        frm = ttk.Frame(self, padding=14)
        frm.pack(fill="both", expand=True)

        # 1. 배경색
        f1 = ttk.LabelFrame(frm, text=" 1. 이북 배경색 ", padding=10)
        f1.grid(row=0, column=0, sticky="ew")
        self.swatch = tk.Label(f1, width=6, relief="solid", bd=1)
        self.swatch.grid(row=0, column=0, rowspan=2, padx=(0, 10), sticky="ns")
        self.lbl_bg = ttk.Label(f1, width=9)
        self.lbl_bg.grid(row=0, column=1, sticky="w")
        ttk.Button(f1, text="색 선택…", command=self.pick_color).grid(row=0, column=2, padx=4)
        ttk.Button(f1, text="기본값", command=lambda: self.set_bg(DEFAULT_BG)).grid(row=0, column=3)
        sf = ttk.Frame(f1)
        sf.grid(row=1, column=1, columnspan=3, sticky="w", pady=(6, 0))
        ttk.Radiobutton(sf, text="그라데이션 (가운데 밝게)", value="gradient", variable=self.v_bgstyle,
                        command=self.redraw).pack(side="left")
        ttk.Radiobutton(sf, text="단색", value="solid", variable=self.v_bgstyle,
                        command=self.redraw).pack(side="left", padx=(12, 0))
        pf = ttk.Frame(f1)
        pf.grid(row=2, column=0, columnspan=4, sticky="w", pady=(8, 0))
        for c in ["#2d4258", "#1c2a39", "#3b3b3b", "#5a4632", "#2f4f3a", "#6b2d2d", "#e9e4da", "#ffffff"]:
            b = tk.Label(pf, bg=c, width=3, relief="solid", bd=1, cursor="hand2")
            b.pack(side="left", padx=2)
            b.bind("<Button-1>", lambda e, c=c: self.set_bg(c))

        # 2. 넘김 소리
        f2 = ttk.LabelFrame(frm, text=" 2. 책 넘기는 소리 ", padding=10)
        f2.grid(row=1, column=0, sticky="ew", pady=10)
        f2.columnconfigure(1, weight=1)
        ttk.Radiobutton(f2, text="기본 소리 (종이 넘김 효과음)", value="synth",
                        variable=self.v_sndmode).grid(row=0, column=0, columnspan=3, sticky="w")
        ttk.Radiobutton(f2, text="저장된 사운드 파일 사용 (mp3, wav, ogg, m4a)", value="file",
                        variable=self.v_sndmode).grid(row=1, column=0, columnspan=3, sticky="w", pady=(4, 0))
        ttk.Entry(f2, textvariable=self.v_sndfile, width=44).grid(row=2, column=0, columnspan=2, sticky="ew", pady=(4, 0))
        ttk.Button(f2, text="파일 선택…", command=self.pick_sound).grid(row=2, column=2, padx=(4, 0), pady=(4, 0))
        ttk.Button(f2, text="▶ 미리듣기", command=self.preview_sound).grid(row=3, column=2, sticky="e", pady=(4, 0))
        ttk.Label(f2, text="선택한 파일은 이북 폴더(files)에 복사되어 웹에서도 재생됩니다.\n"
                           "짧은 파일(1초 안팎)이 좋습니다.", foreground="#555").grid(
            row=3, column=0, columnspan=2, sticky="w", pady=(4, 0))

        # 3. 가운데 음영
        f3 = ttk.LabelFrame(frm, text=" 3. 페이지 가운데 회색 음영 진하기 ", padding=10)
        f3.grid(row=2, column=0, sticky="ew")
        row = ttk.Frame(f3)
        row.pack(fill="x")
        ttk.Scale(row, from_=0, to=60, orient="horizontal", length=300, variable=self.v_spine,
                  command=lambda v: (self.v_spine.set(round(float(v))), self.redraw())).pack(side="left")
        self.lbl_spine = ttk.Label(row, width=6)
        self.lbl_spine.pack(side="left", padx=8)
        ttk.Button(row, text="기본값(21%)", command=lambda: (self.v_spine.set(DEFAULT_SPINE), self.redraw())).pack(side="left")
        self.canvas = tk.Canvas(f3, width=420, height=150, highlightthickness=0)
        self.canvas.pack(pady=(8, 0))
        ttk.Label(f3, text="미리보기는 대략적인 모습입니다. 0%면 음영이 없습니다.", foreground="#555").pack(anchor="w")

        btns = ttk.Frame(frm)
        btns.grid(row=3, column=0, sticky="e", pady=(12, 0))
        ttk.Button(btns, text="저장", command=self.save).pack(side="left", padx=4)
        ttk.Button(btns, text="취소", command=self.destroy).pack(side="left")
        self.bind("<Escape>", lambda e: self.destroy())

        self.set_bg(self.v_bg.get())
        self.grab_set()

    def set_bg(self, c):
        self.v_bg.set(c.lower())
        self.redraw()

    def pick_color(self):
        rgb, hx = colorchooser.askcolor(color=self.v_bg.get(), title="배경색 선택", parent=self)
        if hx:
            self.set_bg(hx)

    def pick_sound(self):
        p = filedialog.askopenfilename(title="넘김 소리 파일 선택", filetypes=SOUND_TYPES, parent=self)
        if p:
            self.v_sndfile.set(os.path.normpath(p))
            self.v_sndmode.set("file")

    def preview_sound(self):
        p = self.v_sndfile.get().strip()
        if not os.path.isfile(p):
            messagebox.showinfo(APP_NAME, "사운드 파일을 먼저 선택하세요.", parent=self)
        elif not play_sound_file(p):
            messagebox.showinfo(APP_NAME, "이 PC에서는 미리듣기를 할 수 없습니다.\n이북 미리보기에서 확인하세요.", parent=self)

    def redraw(self):
        bg = self.v_bg.get()
        self.swatch.configure(bg=bg)
        self.lbl_bg.configure(text=bg)
        sp = int(self.v_spine.get())
        self.lbl_spine.configure(text="%d%%" % sp)
        cv = self.canvas
        cv.delete("all")
        W, H = 420, 150
        if self.v_bgstyle.get() == "solid":
            cv.create_rectangle(0, 0, W, H, fill=bg, outline="")
        else:  # 가운데 밝은 타원 그라데이션 흉내
            steps = 24
            for i in range(steps):
                t = i / (steps - 1)
                col = _mix(bg, -0.4 * (1 - t)) if t < 0.6 else _mix(bg, 0.25 * (t - 0.6) / 0.4)
                k = 1 - t
                cv.create_oval(W / 2 - W * 0.75 * k - 2, H / 2 - H * 0.9 * k - 2,
                               W / 2 + W * 0.75 * k + 2, H / 2 + H * 0.9 * k + 2, fill=col, outline="")
        # 펼친 책 두 쪽
        x0, x1, x2, y0, y1 = 110, 210, 310, 18, 132
        cv.create_rectangle(x0, y0, x2, y1, fill="#ffffff", outline="")
        a = sp / 100.0
        n = 40
        for i in range(n):  # 가운데로 갈수록 진해지는 음영 (뷰어와 같은 곡선)
            t = (i + 1) / n
            if t < .45:
                al = a * .238 * (t / .45)
            elif t < .85:
                al = a * (.238 + (.667 - .238) * (t - .45) / .4)
            else:
                al = a * (.667 + (1 - .667) * (t - .85) / .15)
            g = round(255 * (1 - al) + 40 * al)
            col = "#%02x%02x%02x" % (g, g, g)
            w = (x1 - x0) * 0.5 / n
            cv.create_rectangle(x1 - (x1 - x0) * 0.5 + i * w, y0, x1 - (x1 - x0) * 0.5 + (i + 1) * w + 1, y1, fill=col, outline="")
            cv.create_rectangle(x1 + (x1 - x0) * 0.5 - (i + 1) * w - 1, y0, x1 + (x1 - x0) * 0.5 - i * w, y1, fill=col, outline="")
        for yy in range(30, 124, 12):
            cv.create_line(x0 + 12, yy, x1 - 18, yy, fill="#c8c8c8")
            cv.create_line(x1 + 18, yy, x2 - 12, yy, fill="#c8c8c8")

    def save(self):
        mode = self.v_sndmode.get()
        snd = self.v_sndfile.get().strip()
        if mode == "file" and not os.path.isfile(snd):
            messagebox.showwarning(APP_NAME, "사운드 파일을 찾을 수 없습니다. 파일을 선택하거나 '기본 소리'를 고르세요.", parent=self)
            return
        self.app.settings.update({
            "bg_color": self.v_bg.get(), "bg_style": self.v_bgstyle.get(),
            "sound_mode": mode, "sound_file": snd, "spine_shadow": int(self.v_spine.get()),
        })
        save_settings(self.app.settings)
        self.app.log("환경설정을 저장했습니다. 다음에 만드는 이북부터 적용됩니다.")
        self.destroy()


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("%s %s" % (APP_NAME, VERSION))
        self.geometry("980x760")
        self.minsize(860, 640)
        self.settings = load_settings()
        self.pdf_info = None
        self.worker = None
        self.cancel_flag = threading.Event()
        self.q = queue.Queue()
        self.last_out = None

        style = ttk.Style(self)
        if "vista" in style.theme_names():
            style.theme_use("vista")
        default_font = ("Malgun Gothic", 10)
        self.option_add("*Font", default_font)
        style.configure(".", font=default_font)
        style.configure("Big.TButton", font=("Malgun Gothic", 11, "bold"), padding=(14, 6))
        style.configure("Treeview", rowheight=24)

        self._build_ui()
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.after(100, self._poll)

    # ------------------------------------------------------------ 화면 구성
    def _build_ui(self):
        s = self.settings
        root = ttk.Frame(self, padding=10)
        root.pack(fill="both", expand=True)
        root.columnconfigure(0, weight=1)
        root.rowconfigure(2, weight=1)

        # 1. 파일
        f1 = ttk.LabelFrame(root, text=" 1. PDF 파일과 저장 위치 ", padding=8)
        f1.grid(row=0, column=0, sticky="ew")
        f1.columnconfigure(1, weight=1)
        self.v_pdf = tk.StringVar()
        self.v_out = tk.StringVar()
        ttk.Label(f1, text="PDF 파일").grid(row=0, column=0, sticky="w")
        ttk.Entry(f1, textvariable=self.v_pdf).grid(row=0, column=1, sticky="ew", padx=6)
        ttk.Button(f1, text="PDF 선택…", command=self.choose_pdf).grid(row=0, column=2)
        ttk.Label(f1, text="출력 폴더").grid(row=1, column=0, sticky="w", pady=(6, 0))
        ttk.Entry(f1, textvariable=self.v_out).grid(row=1, column=1, sticky="ew", padx=6, pady=(6, 0))
        ttk.Button(f1, text="폴더 선택…", command=self.choose_out).grid(row=1, column=2, pady=(6, 0))
        self.lbl_info = ttk.Label(f1, text="PDF를 선택하면 페이지 수와 목차(책갈피)를 자동으로 읽습니다.", foreground="#555")
        self.lbl_info.grid(row=2, column=1, sticky="w", padx=6, pady=(6, 0))

        # 2. 정보 / 옵션
        f2 = ttk.LabelFrame(root, text=" 2. 이북 정보와 옵션 ", padding=8)
        f2.grid(row=1, column=0, sticky="ew", pady=8)
        f2.columnconfigure(1, weight=1)
        self.v_title = tk.StringVar()
        self.v_desc = tk.StringVar()
        self.v_home = tk.StringVar(value=s.get("home_url", ""))
        ttk.Label(f2, text="제목").grid(row=0, column=0, sticky="w")
        ttk.Entry(f2, textvariable=self.v_title).grid(row=0, column=1, columnspan=5, sticky="ew", padx=6)
        ttk.Label(f2, text="부제/설명").grid(row=1, column=0, sticky="w", pady=(6, 0))
        ttk.Entry(f2, textvariable=self.v_desc).grid(row=1, column=1, columnspan=5, sticky="ew", padx=6, pady=(6, 0))
        ttk.Label(f2, text="홈페이지 주소").grid(row=2, column=0, sticky="w", pady=(6, 0))
        ttk.Entry(f2, textvariable=self.v_home).grid(row=2, column=1, columnspan=5, sticky="ew", padx=6, pady=(6, 0))

        opt = ttk.Frame(f2)
        opt.grid(row=3, column=0, columnspan=6, sticky="w", pady=(8, 0))
        self.v_download = tk.BooleanVar(value=s.get("allow_download", False))
        self.v_sound = tk.BooleanVar(value=s.get("flip_sound", True))
        self.v_width = tk.StringVar(value=str(s.get("width", 1800)))
        self.v_quality = tk.StringVar(value=str(s.get("quality", 85)))
        self.v_auto = tk.StringVar(value=str(s.get("autoplay", 4)))
        ttk.Checkbutton(opt, text="PDF 다운로드 버튼 허용", variable=self.v_download).pack(side="left")
        ttk.Checkbutton(opt, text="넘김 소리", variable=self.v_sound).pack(side="left", padx=(14, 0))
        ttk.Label(opt, text="   페이지 폭(px)").pack(side="left")
        ttk.Combobox(opt, textvariable=self.v_width, values=WIDTHS, width=6).pack(side="left", padx=4)
        ttk.Label(opt, text="  JPEG 품질").pack(side="left")
        ttk.Spinbox(opt, from_=50, to=100, textvariable=self.v_quality, width=5).pack(side="left", padx=4)
        ttk.Label(opt, text="  자동 넘김(초)").pack(side="left")
        ttk.Spinbox(opt, from_=1, to=30, textvariable=self.v_auto, width=4).pack(side="left", padx=4)

        # 3. 목차 + 게시
        mid = ttk.Frame(root)
        mid.grid(row=2, column=0, sticky="nsew")
        mid.columnconfigure(0, weight=3)
        mid.columnconfigure(1, weight=2)
        mid.rowconfigure(0, weight=1)

        f3 = ttk.LabelFrame(mid, text=" 3. 목차 (더블클릭으로 수정) ", padding=8)
        f3.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        f3.columnconfigure(0, weight=1)
        f3.rowconfigure(0, weight=1)
        self.tree = ttk.Treeview(f3, columns=("page",), selectmode="browse")
        self.tree.heading("#0", text="제목")
        self.tree.heading("page", text="페이지")
        self.tree.column("#0", width=320)
        self.tree.column("page", width=70, anchor="center", stretch=False)
        self.tree.grid(row=0, column=0, sticky="nsew")
        sb = ttk.Scrollbar(f3, orient="vertical", command=self.tree.yview)
        sb.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.bind("<Double-1>", lambda e: self.toc_edit())
        self.tree.bind("<Delete>", lambda e: self.toc_delete())
        tb = ttk.Frame(f3)
        tb.grid(row=0, column=2, sticky="n", padx=(8, 0))
        for text, cmd in [("항목 추가", self.toc_add), ("하위 항목 추가", self.toc_add_child),
                          ("수정", self.toc_edit), ("삭제", self.toc_delete),
                          ("▲ 위로", lambda: self.toc_move(-1)), ("▼ 아래로", lambda: self.toc_move(1)),
                          ("→ 들여쓰기", self.toc_indent), ("← 내어쓰기", self.toc_outdent),
                          (None, None),
                          ("책갈피에서 다시 읽기", self.toc_from_pdf), ("모두 지우기", self.toc_clear)]:
            if text is None:
                ttk.Separator(tb).pack(fill="x", pady=6)
                continue
            ttk.Button(tb, text=text, command=cmd, width=16).pack(fill="x", pady=2)

        f4 = ttk.LabelFrame(mid, text=" 4. 웹 게시 (선택) ", padding=8)
        f4.grid(row=0, column=1, sticky="nsew")
        f4.columnconfigure(0, weight=1)
        self.v_publish = tk.BooleanVar(value=s.get("publish", False))
        self.v_repo = tk.StringVar(value=s.get("repo_dir", ""))
        self.v_sub = tk.StringVar()
        ttk.Checkbutton(f4, text="만든 뒤 깃허브 저장소(ebooks) 폴더에도 넣기",
                        variable=self.v_publish).grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(f4, text="저장소 폴더 (git clone 한 위치)").grid(row=1, column=0, sticky="w", pady=(8, 0))
        rf = ttk.Frame(f4)
        rf.grid(row=2, column=0, sticky="ew")
        rf.columnconfigure(0, weight=1)
        ttk.Entry(rf, textvariable=self.v_repo).grid(row=0, column=0, sticky="ew")
        ttk.Button(rf, text="…", width=3, command=self.choose_repo).grid(row=0, column=1, padx=(4, 0))
        ttk.Label(f4, text="하위 폴더 이름 (예: 115)").grid(row=3, column=0, sticky="w", pady=(8, 0))
        ttk.Entry(f4, textvariable=self.v_sub, width=16).grid(row=4, column=0, sticky="w")
        ttk.Label(f4, text="목록 페이지(index.html)에 표지와 제목이\n자동으로 추가됩니다. 그다음 아래\n'깃허브에 올리기'를 누르면 됩니다.",
                  foreground="#555", justify="left").grid(row=5, column=0, sticky="w", pady=(8, 0))
        self.btn_push = ttk.Button(f4, text="깃허브에 올리기 (git push)", command=self.git_push)
        self.btn_push.grid(row=6, column=0, sticky="ew", pady=(10, 0))
        self.lbl_url = ttk.Label(f4, text="", foreground="#0645ad", cursor="hand2", wraplength=300)
        self.lbl_url.grid(row=7, column=0, sticky="w", pady=(8, 0))
        self.lbl_url.bind("<Button-1>", lambda e: self.lbl_url.cget("text") and webbrowser.open(self.lbl_url.cget("text")))

        # 5. 실행
        f5 = ttk.Frame(root)
        f5.grid(row=3, column=0, sticky="ew", pady=(8, 0))
        f5.columnconfigure(5, weight=1)
        self.btn_build = ttk.Button(f5, text="이북 만들기", style="Big.TButton", command=self.start_build)
        self.btn_build.grid(row=0, column=0)
        self.btn_cancel = ttk.Button(f5, text="중지", command=self.cancel_build, state="disabled")
        self.btn_cancel.grid(row=0, column=1, padx=6)
        self.btn_preview = ttk.Button(f5, text="미리보기", command=self.preview)
        self.btn_preview.grid(row=0, column=2)
        ttk.Button(f5, text="출력 폴더 열기", command=self.open_out).grid(row=0, column=3, padx=6)
        ttk.Button(f5, text="⚙ 환경설정", command=lambda: SettingsDialog(self)).grid(row=0, column=4)
        self.pbar = ttk.Progressbar(f5, mode="determinate")
        self.pbar.grid(row=0, column=5, sticky="ew", padx=(10, 0))

        self.logbox = tk.Text(root, height=7, state="disabled", background="#f7f7f7", relief="flat")
        self.logbox.grid(row=4, column=0, sticky="ew", pady=(8, 0))

    # ------------------------------------------------------------ 로그
    def log(self, msg):
        self.logbox.configure(state="normal")
        self.logbox.insert("end", msg + "\n")
        self.logbox.see("end")
        self.logbox.configure(state="disabled")

    # ------------------------------------------------------------ 파일 선택
    def choose_pdf(self):
        p = filedialog.askopenfilename(title="PDF 파일 선택", filetypes=[("PDF 파일", "*.pdf"), ("모든 파일", "*.*")],
                                       initialdir=self.settings.get("last_dir") or None)
        if p:
            self.load_pdf(p)

    def load_pdf(self, p):
        p = os.path.normpath(p)
        try:
            info = builder.read_pdf_info(p)
        except Exception as e:
            messagebox.showerror(APP_NAME, "PDF를 열 수 없습니다.\n\n%s" % e)
            return
        self.pdf_info = info
        self.loaded_pdf = p
        self.v_pdf.set(p)
        self.settings["last_dir"] = os.path.dirname(p)
        base = os.path.splitext(os.path.basename(p))[0]
        out = os.path.join(os.path.dirname(p), base + "_웹이북")
        self.v_out.set(out)
        self.lbl_info.configure(text="%d쪽 · 첫 페이지 %.0f×%.0fpt · 책갈피 목차 %d개" % (
            info["pages"], info["width"], info["height"], len(info["toc"])))

        prev = self._read_project(out)
        if prev:  # 예전에 만든 적이 있으면 그때 설정을 불러옴
            self.apply_project(prev)
            self.log("예전 설정을 불러왔습니다: %s" % os.path.join(out, "ebook_project.json"))
        else:
            self.v_title.set(info["meta_title"] or base)
            self.v_desc.set("")
            self.set_toc(info["toc"])
            if not info["toc"]:
                self.set_toc([{"title": "표지", "page": 1}])
        self.log("PDF 열기: %s (%d쪽)" % (p, info["pages"]))

    def _read_project(self, out):
        try:
            with open(os.path.join(out, "ebook_project.json"), encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return None

    def apply_project(self, d):
        self.v_title.set(d.get("title", ""))
        self.v_desc.set(d.get("description", ""))
        self.v_home.set(d.get("home_url", self.v_home.get()))
        self.v_download.set(bool(d.get("allow_download")))
        self.v_sound.set(bool(d.get("flip_sound", True)))
        self.v_width.set(str(d.get("width", 1800)))
        self.v_quality.set(str(d.get("quality", 85)))
        self.v_auto.set(str(d.get("autoplay", 4)))
        self.v_sub.set(d.get("subfolder", ""))
        self.set_toc(d.get("toc") or [])

    def choose_out(self):
        p = filedialog.askdirectory(title="출력 폴더 선택")
        if p:
            self.v_out.set(os.path.normpath(p))

    def choose_repo(self):
        p = filedialog.askdirectory(title="ebooks 저장소 폴더 선택")
        if p:
            self.v_repo.set(os.path.normpath(p))

    # ------------------------------------------------------------ 목차
    def max_page(self):
        return self.pdf_info["pages"] if self.pdf_info else 9999

    def set_toc(self, toc):
        self.tree.delete(*self.tree.get_children())
        for it in toc:
            pid = self.tree.insert("", "end", text=it["title"], values=(it["page"],), open=True)
            for ch in it.get("children") or []:
                self.tree.insert(pid, "end", text=ch["title"], values=(ch["page"],))

    def get_toc(self):
        out = []
        for iid in self.tree.get_children(""):
            node = {"title": self.tree.item(iid, "text"), "page": int(self.tree.set(iid, "page"))}
            kids = [{"title": self.tree.item(c, "text"), "page": int(self.tree.set(c, "page"))}
                    for c in self.tree.get_children(iid)]
            if kids:
                node["children"] = kids
            out.append(node)
        return out

    def _sel(self):
        s = self.tree.selection()
        return s[0] if s else None

    def toc_add(self):
        sel = self._sel()
        d = TocDialog(self, page=1, max_page=self.max_page(), heading="목차 항목 추가")
        if not d.result:
            return
        if sel:
            parent = self.tree.parent(sel)
            idx = self.tree.index(sel) + 1
        else:
            parent, idx = "", "end"
        iid = self.tree.insert(parent, idx, text=d.result[0], values=(d.result[1],), open=True)
        self.tree.selection_set(iid)

    def toc_add_child(self):
        sel = self._sel()
        if not sel:
            messagebox.showinfo(APP_NAME, "하위 항목을 넣을 상위 항목을 먼저 선택하세요.")
            return
        parent = self.tree.parent(sel) or sel
        d = TocDialog(self, page=1, max_page=self.max_page(), heading="하위 항목 추가")
        if not d.result:
            return
        if parent == sel:
            iid = self.tree.insert(parent, "end", text=d.result[0], values=(d.result[1],))
        else:
            iid = self.tree.insert(parent, self.tree.index(sel) + 1, text=d.result[0], values=(d.result[1],))
        self.tree.item(parent, open=True)
        self.tree.selection_set(iid)

    def toc_edit(self):
        sel = self._sel()
        if not sel:
            return
        d = TocDialog(self, title=self.tree.item(sel, "text"), page=self.tree.set(sel, "page"),
                      max_page=self.max_page(), heading="목차 항목 수정")
        if d.result:
            self.tree.item(sel, text=d.result[0], values=(d.result[1],))

    def toc_delete(self):
        sel = self._sel()
        if sel:
            self.tree.delete(sel)

    def toc_move(self, step):
        sel = self._sel()
        if not sel:
            return
        parent = self.tree.parent(sel)
        idx = self.tree.index(sel) + step
        if 0 <= idx < len(self.tree.get_children(parent)):
            self.tree.move(sel, parent, idx)

    def toc_indent(self):
        sel = self._sel()
        if not sel or self.tree.parent(sel) or self.tree.get_children(sel):
            return
        prev = self.tree.prev(sel)
        if not prev:
            return
        self.tree.move(sel, prev, "end")
        self.tree.item(prev, open=True)
        self.tree.selection_set(sel)

    def toc_outdent(self):
        sel = self._sel()
        if not sel:
            return
        parent = self.tree.parent(sel)
        if not parent:
            return
        self.tree.move(sel, "", self.tree.index(parent) + 1)
        self.tree.selection_set(sel)

    def toc_from_pdf(self):
        if not self.pdf_info:
            return
        if not self.pdf_info["toc"]:
            messagebox.showinfo(APP_NAME, "이 PDF에는 책갈피(목차) 정보가 없습니다.\n'항목 추가'로 직접 입력하세요.")
            return
        if messagebox.askyesno(APP_NAME, "지금 목차를 지우고 PDF 책갈피로 다시 채울까요?"):
            self.set_toc(self.pdf_info["toc"])

    def toc_clear(self):
        if self.tree.get_children() and messagebox.askyesno(APP_NAME, "목차를 모두 지울까요?"):
            self.set_toc([])

    # ------------------------------------------------------------ 변환
    def collect_opts(self):
        def num(v, default, lo, hi):
            try:
                return max(lo, min(hi, int(float(v))))
            except ValueError:
                return default
        return {
            "title": self.v_title.get().strip(),
            "description": self.v_desc.get().strip(),
            "home_url": self.v_home.get().strip(),
            "allow_download": self.v_download.get(),
            "flip_sound": self.v_sound.get(),
            "width": num(self.v_width.get(), 1800, 600, 4000),
            "quality": num(self.v_quality.get(), 85, 30, 100),
            "autoplay": num(self.v_auto.get(), 4, 1, 60),
            "thumb_width": 240,
            "subfolder": self.v_sub.get().strip(),
            "toc": self.get_toc(),
            # 환경설정 값
            # 기본 배경(남색 그라데이션)이면 비워서 원래 뷰어 배경을 그대로 씀
            "bg_color": "" if (self.settings.get("bg_color") or DEFAULT_BG) == DEFAULT_BG
            and self.settings.get("bg_style", "gradient") == "gradient" else self.settings.get("bg_color", DEFAULT_BG),
            "bg_style": self.settings.get("bg_style", "gradient"),
            "spine_shadow": int(self.settings.get("spine_shadow", DEFAULT_SPINE)),
            "sound_file": self.settings.get("sound_file", "") if self.settings.get("sound_mode") == "file" else "",
        }

    def start_build(self):
        pdf, out = self.v_pdf.get().strip(), self.v_out.get().strip()
        if not pdf or not os.path.isfile(pdf):
            messagebox.showwarning(APP_NAME, "PDF 파일을 선택하세요.")
            return
        if not self.pdf_info or os.path.normpath(pdf) != getattr(self, "loaded_pdf", None):
            self.load_pdf(pdf)
            if not self.pdf_info:
                return
        if not out:
            messagebox.showwarning(APP_NAME, "출력 폴더를 정하세요.")
            return
        opts = self.collect_opts()
        if not opts["title"]:
            messagebox.showwarning(APP_NAME, "제목을 입력하세요.")
            return
        bad = [t["title"] for t in opts["toc"] if t["page"] > self.pdf_info["pages"]]
        if bad:
            messagebox.showwarning(APP_NAME, "목차 페이지가 전체 쪽수보다 큽니다: %s" % ", ".join(bad))
            return
        publish = self.v_publish.get()
        if publish:
            if not os.path.isdir(self.v_repo.get()):
                messagebox.showwarning(APP_NAME, "깃허브 저장소 폴더를 선택하세요.")
                return
            if not opts["subfolder"]:
                messagebox.showwarning(APP_NAME, "저장소 하위 폴더 이름을 입력하세요 (예: 115).")
                return
            if os.path.isdir(os.path.join(self.v_repo.get(), opts["subfolder"])) and not messagebox.askyesno(
                    APP_NAME, "저장소에 '%s' 폴더가 이미 있습니다. 새 이북으로 바꿀까요?" % opts["subfolder"]):
                return
        if os.path.isdir(out) and os.listdir(out) and not os.path.exists(os.path.join(out, "ebook_project.json")):
            if not messagebox.askyesno(APP_NAME, "출력 폴더에 다른 파일이 있습니다.\n그래도 이 폴더에 만들까요?\n\n%s" % out):
                return

        self.remember(opts)
        self.cancel_flag.clear()
        self.btn_build.configure(state="disabled")
        self.btn_cancel.configure(state="normal")
        self.pbar.configure(value=0, maximum=self.pdf_info["pages"])
        repo, sub = self.v_repo.get(), opts["subfolder"]

        def work():
            try:
                builder.build_ebook(pdf, out, opts,
                                    progress=lambda d, t: self.q.put(("progress", d)),
                                    log=lambda m: self.q.put(("log", m)),
                                    cancel=self.cancel_flag.is_set)
                if publish:
                    builder.publish_to_repo(out, repo, sub, opts["title"], log=lambda m: self.q.put(("log", m)))
                self.q.put(("done", out))
            except builder.Cancelled:
                self.q.put(("cancelled", None))
            except Exception as e:
                self.q.put(("error", "%s\n\n%s" % (e, traceback.format_exc())))

        self.worker = threading.Thread(target=work, daemon=True)
        self.worker.start()

    def cancel_build(self):
        self.cancel_flag.set()
        self.log("중지하는 중…")

    def _poll(self):
        try:
            while True:
                kind, val = self.q.get_nowait()
                if kind == "progress":
                    self.pbar.configure(value=val)
                elif kind == "log":
                    self.log(val)
                elif kind in ("done", "cancelled", "error"):
                    self.btn_build.configure(state="normal")
                    self.btn_cancel.configure(state="disabled")
                    if kind == "done":
                        self.last_out = val
                        if messagebox.askyesno(APP_NAME, "이북을 만들었습니다.\n\n%s\n\n지금 미리보기로 열까요?" % val):
                            self.preview()
                    elif kind == "cancelled":
                        self.log("중지했습니다.")
                    else:
                        self.log("오류: " + val)
                        messagebox.showerror(APP_NAME, "변환 중 오류가 났습니다.\n\n" + val.split("\n\n")[0])
                elif kind == "git":
                    self.btn_push.configure(state="normal")
                    ok, msg = val
                    self.log(msg)
                    if ok:
                        messagebox.showinfo(APP_NAME, "깃허브에 올렸습니다. 1~2분 뒤 웹 주소에 반영됩니다.")
                    else:
                        messagebox.showerror(APP_NAME, "올리기에 실패했습니다. 아래 기록을 확인하세요.")
        except queue.Empty:
            pass
        self.after(100, self._poll)

    # ------------------------------------------------------------ 보기 / 게시
    def preview(self):
        out = self.v_out.get().strip() or self.last_out
        index = os.path.join(out or "", "index.html")
        if not os.path.isfile(index):
            messagebox.showinfo(APP_NAME, "아직 만들어진 이북이 없습니다. 먼저 '이북 만들기'를 누르세요.")
            return
        webbrowser.open("file:///" + os.path.abspath(index).replace("\\", "/"))

    def open_out(self):
        out = self.v_out.get().strip()
        if out and os.path.isdir(out):
            open_folder(out)
        else:
            messagebox.showinfo(APP_NAME, "출력 폴더가 아직 없습니다.")

    def git_push(self):
        repo = self.v_repo.get().strip()
        if not os.path.isdir(os.path.join(repo, ".git")):
            messagebox.showwarning(APP_NAME, "저장소 폴더(git clone 한 폴더)를 선택하세요.")
            return
        if not shutil.which("git"):
            messagebox.showerror(APP_NAME, "git 프로그램을 찾을 수 없습니다. Git for Windows를 설치하거나\nGitHub Desktop으로 올려 주세요.")
            return
        sub = self.v_sub.get().strip()
        msg = "이북 추가/수정: %s" % (self.v_title.get().strip() or sub or "update")
        self.btn_push.configure(state="disabled")
        self.log("깃허브에 올리는 중…")
        self.remember(self.collect_opts())

        def work():
            flags = 0x08000000 if sys.platform.startswith("win") else 0  # CREATE_NO_WINDOW
            logs = []

            def run(*args):
                r = subprocess.run(["git", "-C", repo] + list(args), capture_output=True, text=True,
                                   encoding="utf-8", errors="replace", creationflags=flags)
                logs.append("$ git " + " ".join(args) + "\n" + (r.stdout + r.stderr).strip())
                return r.returncode
            try:
                run("add", "-A")
                if run("diff", "--cached", "--quiet") == 0:
                    logs.append("올릴 변경 내용이 없습니다.")
                    self.q.put(("git", (True, "\n".join(logs))))
                    return
                if run("commit", "-m", msg) != 0 or run("push") != 0:
                    self.q.put(("git", (False, "\n".join(logs))))
                    return
                self.q.put(("git", (True, "\n".join(logs))))
            except Exception as e:
                self.q.put(("git", (False, "\n".join(logs) + "\n" + str(e))))

        threading.Thread(target=work, daemon=True).start()
        url = self.pages_url(repo, sub)
        if url:
            self.lbl_url.configure(text=url)

    def pages_url(self, repo, sub):
        """origin 주소에서 GitHub Pages 주소를 추정합니다."""
        try:
            r = subprocess.run(["git", "-C", repo, "remote", "get-url", "origin"], capture_output=True, text=True,
                               creationflags=0x08000000 if sys.platform.startswith("win") else 0)
            u = r.stdout.strip()
            m = re.search(r"github\.com[:/]([^/]+)/([^/.]+)", u)
            if m:
                return "https://%s.github.io/%s/%s" % (m.group(1).lower(), m.group(2), (sub + "/") if sub else "")
        except Exception:
            pass
        return ""

    # ------------------------------------------------------------ 설정 저장
    def remember(self, opts):
        self.settings.update({
            "home_url": opts["home_url"], "allow_download": opts["allow_download"],
            "flip_sound": opts["flip_sound"], "width": opts["width"], "quality": opts["quality"],
            "autoplay": opts["autoplay"], "publish": self.v_publish.get(), "repo_dir": self.v_repo.get(),
        })
        save_settings(self.settings)

    def on_close(self):
        if self.worker and self.worker.is_alive():
            if not messagebox.askyesno(APP_NAME, "변환 중입니다. 중지하고 끝낼까요?"):
                return
            self.cancel_flag.set()
        save_settings(self.settings)
        self.destroy()


def main():
    app = App()
    if len(sys.argv) > 1 and sys.argv[1].lower().endswith(".pdf") and os.path.isfile(sys.argv[1]):
        app.after(200, lambda: app.load_pdf(sys.argv[1]))  # PDF를 exe 위로 끌어다 놓아도 열림
    app.mainloop()


if __name__ == "__main__":
    main()
