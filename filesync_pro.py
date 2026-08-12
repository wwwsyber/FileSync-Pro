#!/usr/bin/env python3
"""
FileSync Pro — 文件对比与同步工具
用法: python filesync_pro.py
依赖: Python 3.8+ (仅使用标准库)
"""

import os
import json
import hashlib
import shutil
import difflib
import threading
import fnmatch
from datetime import datetime
from tkinter import (
    Tk, Toplevel, Frame, Label, Button, Entry, Checkbutton, Menu,
    StringVar, BooleanVar, DoubleVar, Text, Scrollbar,
    BOTH, LEFT, RIGHT, TOP, BOTTOM, X, Y, END, NONE, DISABLED,
    NORMAL, VERTICAL, HORIZONTAL, W, E, WORD, CENTER,
    filedialog, messagebox,
)
from tkinter import ttk


# ────────────────────── 配置文件路径 ──────────────────────
CONFIG_PATH = os.path.join(os.path.expanduser("~"), ".filesync_pro.json")


# ────────────────────── 色彩常量 ──────────────────────
class C:
    BG       = "#0f1117"
    SURFACE  = "#181b23"
    SURFACE2 = "#1f2330"
    SURFACE3 = "#272b3a"
    ACCENT   = "#5b7fff"
    GREEN    = "#3dd68c"
    YELLOW   = "#f0c95b"
    RED      = "#f06565"
    BLUE     = "#5baaf0"
    PURPLE   = "#a78bfa"
    TEXT     = "#e4e8f1"
    DIM      = "#6b7394"
    BORDER   = "#2a2f40"


# ────────────────────── 工具函数 ──────────────────────
def fmt_size(n):
    if n is None:
        return "—"
    for u in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024:
            return f"{n:.1f} {u}" if u != "B" else f"{int(n)} B"
        n /= 1024
    return f"{n:.1f} PB"


def fmt_time(ts):
    if not ts:
        return "—"
    return datetime.fromtimestamp(ts).strftime("%Y-%m-%d  %H:%M:%S")


def read_text(path):
    try:
        with open(path, "rb") as f:
            if b"\x00" in f.read(8192):
                return None
        for enc in ("utf-8", "gbk", "gb2312", "latin-1"):
            try:
                with open(path, "r", encoding=enc, errors="strict") as fh:
                    return fh.readlines()
            except (UnicodeDecodeError, UnicodeError):
                continue
        return None
    except OSError:
        return None


# ───────────────────── 状态常量 & 结果类 ─────────────────────
SAME  = "same"
DIFF  = "diff"
LONLY = "left"
RONLY = "right"
ERROR = "error"

STATUS_ORDER = {SAME: 0, DIFF: 1, LONLY: 2, RONLY: 3, ERROR: 4}


class Result:
    __slots__ = ("rel", "status", "li", "ri")

    def __init__(self, rel, status, li=None, ri=None):
        self.rel = rel
        self.status = status
        self.li = li if li else {}
        self.ri = ri if ri else {}

    @property
    def name(self):
        return os.path.basename(self.rel) or self.rel

    @property
    def is_dir(self):
        return self.li.get("d") or self.ri.get("d")

    def size(self, side):
        info = self.li if side == "l" else self.ri
        return None if info.get("d") else info.get("s")

    def mtime(self, side):
        info = self.li if side == "l" else self.ri
        return info.get("m")


# ─────────────────── 文件夹比较引擎 ───────────────────
class Engine:
    def __init__(self):
        self.ldir = ""
        self.rdir = ""
        self.stop_flag = False

    def scan(self, d):
        out = {}
        try:
            for root, dirs, files in os.walk(d):
                for dn in dirs:
                    r = os.path.relpath(os.path.join(root, dn), d).replace("\\", "/")
                    out[r] = {"d": True, "s": 0, "m": 0}
                for fn in files:
                    fp = os.path.join(root, fn)
                    r = os.path.relpath(fp, d).replace("\\", "/")
                    try:
                        st = os.stat(fp)
                        out[r] = {"d": False, "s": st.st_size, "m": st.st_mtime}
                    except OSError:
                        pass
        except OSError:
            pass
        return out

    @staticmethod
    def _hash(path):
        h = hashlib.md5()
        try:
            with open(path, "rb") as f:
                while True:
                    chunk = f.read(65536)
                    if not chunk:
                        break
                    h.update(chunk)
            return h.hexdigest()
        except OSError:
            return None

    def compare(self, ld, rd, cb=None):
        self.stop_flag = False
        self.ldir, self.rdir = ld, rd
        ls = self.scan(ld)
        if self.stop_flag:
            return []
        rs = self.scan(rd)
        if self.stop_flag:
            return []
        keys = sorted(set(ls) | set(rs))
        total = len(keys)
        out = []
        for i, k in enumerate(keys):
            if self.stop_flag:
                break
            in_l = k in ls
            in_r = k in rs
            if in_l and not in_r:
                out.append(Result(k, LONLY, li=ls[k]))
            elif not in_l and in_r:
                out.append(Result(k, RONLY, ri=rs[k]))
            else:
                li, ri = ls[k], rs[k]
                if li.get("d") and ri.get("d"):
                    out.append(Result(k, SAME, li, ri))
                elif li.get("d") != ri.get("d"):
                    out.append(Result(k, DIFF, li, ri))
                else:
                    if li["s"] == ri["s"]:
                        h1 = self._hash(os.path.join(ld, k))
                        h2 = self._hash(os.path.join(rd, k))
                        st = SAME if (h1 and h1 == h2) else DIFF
                    else:
                        st = DIFF
                    out.append(Result(k, st, li, ri))
            if cb:
                cb(i + 1, total, k)
        return out

    def stop(self):
        self.stop_flag = True


# ═══════════════ 侧边差异查看器窗口 ═══════════════
class DiffWindow(Toplevel):
    def __init__(self, master, lp, rp, name):
        super().__init__(master)
        self.title("差异对比 — " + name)
        self.configure(bg=C.BG)
        self.geometry("1060x680")
        self._build(lp, rp, name)

    def _read(self, p):
        return read_text(p) if p and os.path.exists(p) else None

    def _make_text(self, parent, title):
        Label(parent, text=title, bg=C.SURFACE2, fg=C.TEXT,
              font=("Segoe UI", 9, "bold"), anchor=W).pack(fill=X)
        sf = Frame(parent, bg=C.BG)
        sf.pack(fill=BOTH, expand=True)
        sy = Scrollbar(sf, orient=VERTICAL)
        sx = Scrollbar(sf, orient=HORIZONTAL)
        t = Text(sf, bg=C.SURFACE, fg=C.TEXT, insertbackground=C.TEXT,
                 selectbackground=C.ACCENT, font=("Consolas", 11),
                 wrap=NONE, bd=0, yscrollcommand=sy.set, xscrollcommand=sx.set)
        sy.config(command=t.yview)
        sx.config(command=t.xview)
        sy.pack(side=RIGHT, fill=Y)
        sx.pack(side=BOTTOM, fill=X)
        t.pack(side=LEFT, fill=BOTH, expand=True)
        return t

    def _build(self, lp, rp, name):
        lt = self._read(lp)
        rt = self._read(rp)

        hdr = Frame(self, bg=C.SURFACE2, height=48)
        hdr.pack(fill=X)
        hdr.pack_propagate(False)
        Label(hdr, text=name, bg=C.SURFACE2, fg=C.TEXT,
              font=("Segoe UI", 13, "bold")).pack(side=LEFT, padx=14)
        if lt is not None and rt is not None:
            nd = sum(1 for line in difflib.ndiff(lt, rt) if line[:1] in ("+", "-"))
            if nd:
                Label(hdr, text=f"发现 {nd} 处差异", bg=C.SURFACE2,
                      fg=C.YELLOW, font=("Segoe UI", 10)).pack(side=RIGHT, padx=14)
            else:
                Label(hdr, text="文件完全相同", bg=C.SURFACE2,
                      fg=C.GREEN, font=("Segoe UI", 10)).pack(side=RIGHT, padx=14)

        pf = Frame(self, bg=C.BG, height=28)
        pf.pack(fill=X)
        pf.pack_propagate(False)
        Label(pf, text=lp or "(不存在)", bg=C.BG, fg=C.DIM,
              font=("Consolas", 9), anchor=W).pack(side=LEFT, padx=14)
        Label(pf, text=rp or "(不存在)", bg=C.BG, fg=C.DIM,
              font=("Consolas", 9), anchor=E).pack(side=RIGHT, padx=14)

        pw = ttk.PanedWindow(self, orient=HORIZONTAL)
        pw.pack(fill=BOTH, expand=True, padx=4, pady=4)
        lf = Frame(pw, bg=C.BG)
        rf = Frame(pw, bg=C.BG)
        self.lt = self._make_text(lf, "◀  左侧（原始）")
        self.rt = self._make_text(rf, "右侧（修改）  ▶")
        pw.add(lf, weight=1)
        pw.add(rf, weight=1)

        for t in (self.lt, self.rt):
            t.tag_configure("add",  background="#163028", foreground="#5ae0a0")
            t.tag_configure("rem",  background="#301616", foreground="#f08080")
            t.tag_configure("chg",  background="#2e2a10", foreground="#e8c55b")
            t.tag_configure("lnum", foreground=C.DIM)

        self._fill(lt, rt)

    def _fill(self, lt, rt):
        if lt is None and rt is None:
            for t in (self.lt, self.rt):
                t.insert(END, "(二进制文件或文件不存在)\n")
                t.config(state=DISABLED)
            return
        if lt is None:
            self.lt.insert(END, "(文件不存在)\n")
            self.lt.config(state=DISABLED)
            self._show_one(self.rt, rt)
            return
        if rt is None:
            self._show_one(self.lt, lt)
            self.rt.insert(END, "(文件不存在)\n")
            self.rt.config(state=DISABLED)
            return

        lpad, rpad = [], []
        for line in difflib.ndiff(lt, rt):
            tag = line[:2]
            if tag == "  ":
                lpad.append(("", line[2:]))
                rpad.append(("", line[2:]))
            elif tag == "- ":
                lpad.append(("rem", line[2:]))
            elif tag == "+ ":
                rpad.append(("add", line[2:]))
        mx = max(len(lpad), len(rpad))
        while len(lpad) < mx:
            lpad.append(("", ""))
        while len(rpad) < mx:
            rpad.append(("", ""))
        for i in range(mx):
            for t, arr in ((self.lt, lpad), (self.rt, rpad)):
                tg, txt = arr[i]
                ln = f"{i + 1:>5}  "
                t.insert(END, ln, "lnum")
                t.insert(END, txt + "\n", tg)
        for t in (self.lt, self.rt):
            t.config(state=DISABLED)

    def _show_one(self, t, lines):
        for i, line in enumerate(lines):
            t.insert(END, f"{i + 1:>5}  ", "lnum")
            t.insert(END, line)
        t.config(state=DISABLED)


# ═══════════════ 同步配置对话框 (已修复) ═══════════════
class SyncDlg(Toplevel):
    def __init__(self, master, items):
        super().__init__(master)
        self.result = None
        self.items = items
        self.title("同步操作")
        self.configure(bg=C.BG)
        self.resizable(False, False)
        self.transient(master)
        self.grab_set()
        # 禁用窗口装饰的调整手柄（部分平台）
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self._build()
        # 先计算布局，再定位并显示
        self.update_idletasks()
        self._center(master)
        # 强制置顶并获取焦点
        self.lift()
        self.focus_force()

    def _center(self, parent):
        """将对话框居中放置在父窗口上方"""
        self.update_idletasks()
        w = self.winfo_reqwidth()
        h = self.winfo_reqheight()
        # 若 reqwidth/reqheight 异常小，使用回退尺寸
        if w < 200:
            w = 540
        if h < 200:
            h = 460
        pw = parent.winfo_width()
        ph = parent.winfo_height()
        px = parent.winfo_rootx()
        py = parent.winfo_rooty()
        x = px + (pw - w) // 2
        y = py + (ph - h) // 2
        self.geometry(f"{w}x{h}+{x}+{y}")

    def _build(self):
        lo = sum(1 for r in self.items if r.status == LONLY)
        ro = sum(1 for r in self.items if r.status == RONLY)
        df = sum(1 for r in self.items if r.status == DIFF)

        # ── 标题区 ──
        title_fr = Frame(self, bg=C.BG)
        title_fr.pack(fill=X, padx=24, pady=(20, 2))
        Label(title_fr, text="选择同步方向", bg=C.BG, fg=C.TEXT,
              font=("Segoe UI", 14, "bold")).pack(anchor=W)
        Label(title_fr,
              text=f"已选 {len(self.items)} 项  |  仅左 {lo}  仅右 {ro}  不同 {df}",
              bg=C.BG, fg=C.DIM, font=("Segoe UI", 9)).pack(anchor=W, pady=(2, 0))

        # ── 选项区 ──
        of = Frame(self, bg=C.SURFACE, bd=0, highlightthickness=1,
                    highlightbackground=C.BORDER)
        of.pack(fill=X, padx=24, pady=14)
        self.mode = StringVar(value="l2r")
        options = [
            ("l2r",    "左 → 右  复制左侧文件到右侧",
                       "覆盖右侧对应文件，创建仅左文件"),
            ("r2l",    "右 → 左  复制右侧文件到左侧",
                       "覆盖左侧对应文件，创建仅右文件"),
            ("mirror", "镜像（左 → 右）",
                       "右侧与左侧完全一致，删除右侧多余文件"),
        ]
        for val, txt, desc in options:
            f = Frame(of, bg=C.SURFACE)
            f.pack(fill=X, padx=14, pady=8)
            ttk.Radiobutton(f, text=txt, variable=self.mode, value=val).pack(anchor=W)
            Label(f, text=desc, bg=C.SURFACE, fg=C.DIM,
                  font=("Segoe UI", 8)).pack(anchor=W, padx=22)

        # ── 分隔线 ──
        sep = Frame(self, bg=C.BORDER, height=1)
        sep.pack(fill=X, padx=24, pady=(0, 10))

        # ── 按钮区（关键修复） ──
        bf = Frame(self, bg=C.BG)
        bf.pack(fill=X, padx=24, pady=(0, 20))

        # 取消按钮
        cancel_btn = Button(
            bf, text="取消", command=self.destroy,
            bg=C.SURFACE3, fg=C.TEXT, activebackground=C.BORDER,
            activeforeground=C.TEXT, font=("Segoe UI", 10),
            relief="flat", padx=20, pady=8, cursor="hand2",
            width=10,
        )
        cancel_btn.pack(side=RIGHT, padx=(6, 0))

        # 确认按钮
        ok_btn = Button(
            bf, text="开始同步", command=self._ok,
            bg=C.ACCENT, fg="#ffffff", activebackground="#4a6dee",
            activeforeground="#ffffff", font=("Segoe UI", 10, "bold"),
            relief="flat", padx=20, pady=8, cursor="hand2",
            width=10,
        )
        ok_btn.pack(side=RIGHT, padx=(0, 6))

        # 绑定 Enter / Escape 快捷键
        self.bind("<Return>", lambda e: self._ok())
        self.bind("<Escape>", lambda e: self.destroy())

    def _ok(self):
        self.result = self.mode.get()
        self.destroy()


# ═══════════════════════ 主程序 ═════════════════════════
class App:
    def __init__(self, root):
        self.root = root
        root.title("FileSync Pro — 文件对比与同步")
        root.geometry("1240x860")
        root.minsize(960, 620)
        root.configure(bg=C.BG)

        self.engine = Engine()
        self.busy = False
        self.results = []
        self._map = {}

        # ── 排序状态 ──
        self._sort_col = None
        self._sort_asc = True

        self._styles()
        self._toolbar()
        self._actionbar()
        self._main()
        self._statusbar()
        self._context_menu()
        self._keybinds()

        self._load_config()
        root.protocol("WM_DELETE_WINDOW", self._on_close)

    # ───────────────── 配置 读/写 ─────────────────
    def _load_config(self):
        try:
            if not os.path.exists(CONFIG_PATH):
                return
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                cfg = json.load(f)
            self.lv.set(cfg.get("left_path", ""))
            self.rv.set(cfg.get("right_path", ""))
            self.hide_same.set(cfg.get("hide_same", True))
            self.hide_dir.set(cfg.get("hide_dir", False))
            self.flt.set(cfg.get("filter", "*"))
            self._sort_col = cfg.get("sort_col", None)
            self._sort_asc = cfg.get("sort_asc", True)
            self._update_headings()
        except Exception:
            pass

    def _save_config(self):
        cfg = {
            "left_path":  self.lv.get(),
            "right_path": self.rv.get(),
            "hide_same":  self.hide_same.get(),
            "hide_dir":   self.hide_dir.get(),
            "filter":     self.flt.get(),
            "sort_col":   self._sort_col,
            "sort_asc":   self._sort_asc,
        }
        try:
            with open(CONFIG_PATH, "w", encoding="utf-8") as f:
                json.dump(cfg, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def _on_close(self):
        self._save_config()
        self.root.destroy()

    # ─── ttk 样式 ───
    def _styles(self):
        s = ttk.Style()
        s.theme_use("clam")
        s.configure("T.Treeview",
                    background=C.SURFACE, foreground=C.TEXT,
                    fieldbackground=C.SURFACE, borderwidth=0,
                    font=("Segoe UI", 11), rowheight=36)
        s.configure("T.Treeview.Heading",
                    background=C.SURFACE3, foreground=C.TEXT,
                    font=("Segoe UI", 10, "bold"), borderwidth=0,
                    relief="flat", padding=(8, 6))
        s.map("T.Treeview",
              background=[("selected", C.ACCENT)],
              foreground=[("selected", "#ffffff")])
        s.map("T.Treeview.Heading",
              background=[("active", C.SURFACE3)])
        s.configure("TProgressbar",
                    background=C.ACCENT, troughcolor=C.SURFACE2,
                    borderwidth=0, lightcolor=C.ACCENT, darkcolor=C.ACCENT)
        s.configure("TPanedwindow", background=C.BORDER)

    # ─── 顶部工具栏 ───
    def _toolbar(self):
        tb = Frame(self.root, bg=C.SURFACE, height=80)
        tb.pack(fill=X)
        tb.pack_propagate(False)

        fr = Frame(tb, bg=C.SURFACE)
        fr.pack(fill=BOTH, padx=16, pady=(10, 10))

        # ── 左侧路径 ──
        lf = Frame(fr, bg=C.SURFACE)
        lf.pack(side=LEFT, fill=X, expand=True)
        Label(lf, text="左侧路径", bg=C.SURFACE, fg=C.DIM,
              font=("Segoe UI", 9)).pack(anchor=W, pady=(0, 2))
        lrow = Frame(lf, bg=C.SURFACE)
        lrow.pack(fill=X)
        self.lv = StringVar()
        le = Entry(lrow, textvariable=self.lv, bg=C.BG, fg=C.TEXT,
                   insertbackground=C.TEXT, font=("Consolas", 10),
                   relief="flat", bd=0)
        le.pack(side=LEFT, fill=X, expand=True, ipady=6, ipadx=4)
        le.bind("<FocusOut>", lambda _: self._save_config())
        Button(lrow, text="浏览", command=lambda: self._pick("l"),
               bg=C.SURFACE3, fg=C.TEXT, font=("Segoe UI", 10),
               relief="flat", padx=10, pady=4, cursor="hand2"
               ).pack(side=RIGHT, padx=(6, 0))

        # ── 交换按钮 ──
        swap_frame = Frame(fr, bg=C.SURFACE)
        swap_frame.pack(side=LEFT, padx=14)
        Label(swap_frame, text=" ", bg=C.SURFACE).pack()
        Button(swap_frame, text="⇄", command=self._swap,
               bg=C.SURFACE3, fg=C.ACCENT, font=("Segoe UI", 18, "bold"),
               relief="flat", width=2, cursor="hand2").pack()

        # ── 右侧路径 ──
        rf = Frame(fr, bg=C.SURFACE)
        rf.pack(side=LEFT, fill=X, expand=True)
        Label(rf, text="右侧路径", bg=C.SURFACE, fg=C.DIM,
              font=("Segoe UI", 9)).pack(anchor=W, pady=(0, 2))
        rrow = Frame(rf, bg=C.SURFACE)
        rrow.pack(fill=X)
        self.rv = StringVar()
        re = Entry(rrow, textvariable=self.rv, bg=C.BG, fg=C.TEXT,
                   insertbackground=C.TEXT, font=("Consolas", 10),
                   relief="flat", bd=0)
        re.pack(side=LEFT, fill=X, expand=True, ipady=6, ipadx=4)
        re.bind("<FocusOut>", lambda _: self._save_config())
        Button(rrow, text="浏览", command=lambda: self._pick("r"),
               bg=C.SURFACE3, fg=C.TEXT, font=("Segoe UI", 10),
               relief="flat", padx=10, pady=4, cursor="hand2"
               ).pack(side=RIGHT, padx=(6, 0))

        # ── 对比按钮 ──
        self.go_btn = Button(fr, text="开始对比", command=self._go,
                             bg=C.ACCENT, fg="white",
                             font=("Segoe UI", 12, "bold"),
                             relief="flat", padx=18, pady=8, cursor="hand2")
        self.go_btn.pack(side=RIGHT, padx=(10, 0))

    # ─── 操作栏 ───
    def _actionbar(self):
        ab = Frame(self.root, bg=C.SURFACE2, height=44)
        ab.pack(fill=X)
        ab.pack_propagate(False)
        fr = Frame(ab, bg=C.SURFACE2)
        fr.pack(fill=BOTH, padx=16, pady=4)

        Label(fr, text="过滤:", bg=C.SURFACE2, fg=C.DIM,
              font=("Segoe UI", 9)).pack(side=LEFT, padx=(0, 4))
        self.flt = StringVar(value="*")
        e = Entry(fr, textvariable=self.flt, bg=C.BG, fg=C.TEXT,
                  insertbackground=C.TEXT, font=("Consolas", 10),
                  relief="flat", width=16)
        e.pack(side=LEFT, ipady=3, padx=(0, 10))
        e.bind("<Return>", lambda _: self._refilter())

        self.hide_same = BooleanVar(value=True)
        Checkbutton(fr, text="隐藏相同", variable=self.hide_same,
                    bg=C.SURFACE2, fg=C.TEXT, selectcolor=C.BG,
                    activebackground=C.SURFACE2, activeforeground=C.TEXT,
                    font=("Segoe UI", 9), command=self._refilter
                    ).pack(side=LEFT, padx=6)
        self.hide_dir = BooleanVar()
        Checkbutton(fr, text="隐藏目录", variable=self.hide_dir,
                    bg=C.SURFACE2, fg=C.TEXT, selectcolor=C.BG,
                    activebackground=C.SURFACE2, activeforeground=C.TEXT,
                    font=("Segoe UI", 9), command=self._refilter
                    ).pack(side=LEFT, padx=6)

        Button(fr, text="同步选中", command=self._sync_sel,
               bg=C.SURFACE3, fg=C.YELLOW, font=("Segoe UI", 9, "bold"),
               relief="flat", padx=10).pack(side=RIGHT, padx=4)
        Button(fr, text="取消全选",
               command=lambda: self.tv.selection_remove(*self.tv.selection()),
               bg=C.SURFACE3, fg=C.TEXT, font=("Segoe UI", 9),
               relief="flat", padx=8).pack(side=RIGHT, padx=4)
        Button(fr, text="全选",
               command=lambda: self.tv.selection_set(*self.tv.get_children()),
               bg=C.SURFACE3, fg=C.TEXT, font=("Segoe UI", 9),
               relief="flat", padx=8).pack(side=RIGHT, padx=4)

    # ─── 主体区域 ───
    def _main(self):
        pw = ttk.PanedWindow(self.root, orient=VERTICAL)
        pw.pack(fill=BOTH, expand=True, padx=4, pady=(2, 0))

        # —— 树形列表 ——
        tf = Frame(pw, bg=C.BG)
        cols = ("st", "ls", "rs", "lm", "rm")
        self.tv = ttk.Treeview(tf, columns=cols, style="T.Treeview",
                               selectmode="extended")

        self._HEADINGS = {
            "#0": "文件名",
            "st": "状态",
            "ls": "左侧大小",
            "rs": "右侧大小",
            "lm": "左侧修改时间",
            "rm": "右侧修改时间",
        }
        for col_id, text in self._HEADINGS.items():
            self.tv.heading(col_id, text=text,
                            anchor=W if col_id in ("#0", "st", "lm", "rm") else E,
                            command=lambda c=col_id: self._sort_by(c))

        self.tv.column("#0", width=400, minwidth=200)
        self.tv.column("st", width=100, minwidth=80)
        self.tv.column("ls", width=110, minwidth=80)
        self.tv.column("rs", width=110, minwidth=80)
        self.tv.column("lm", width=170, minwidth=130)
        self.tv.column("rm", width=170, minwidth=130)
        sy = ttk.Scrollbar(tf, orient=VERTICAL, command=self.tv.yview)
        self.tv.configure(yscrollcommand=sy.set)
        self.tv.pack(side=LEFT, fill=BOTH, expand=True)
        sy.pack(side=RIGHT, fill=Y)
        pw.add(tf, weight=3)

        tag_colors = [
            ("same",  C.GREEN),
            ("diff",  C.YELLOW),
            ("left",  C.BLUE),
            ("right", C.PURPLE),
            ("err",   C.RED),
        ]
        for tag, clr in tag_colors:
            self.tv.tag_configure(tag, foreground=clr)

        # —— 预览面板 ——
        pf = Frame(pw, bg=C.BG)
        ph = Frame(pf, bg=C.SURFACE2, height=34)
        ph.pack(fill=X)
        ph.pack_propagate(False)
        Label(ph, text="  文件预览", bg=C.SURFACE2, fg=C.TEXT,
              font=("Segoe UI", 10, "bold")).pack(side=LEFT)
        self.pv_info = Label(ph, text="双击文件查看差异", bg=C.SURFACE2,
                             fg=C.DIM, font=("Segoe UI", 9))
        self.pv_info.pack(side=RIGHT, padx=10)

        sf2 = Frame(pf, bg=C.BG)
        sf2.pack(fill=BOTH, expand=True)
        sy2 = Scrollbar(sf2, orient=VERTICAL)
        self.pv = Text(sf2, bg=C.SURFACE, fg=C.TEXT, insertbackground=C.TEXT,
                       selectbackground=C.ACCENT, font=("Consolas", 11),
                       wrap=NONE, bd=0, state=DISABLED,
                       yscrollcommand=sy2.set)
        sy2.config(command=self.pv.yview)
        sy2.pack(side=RIGHT, fill=Y)
        self.pv.pack(side=LEFT, fill=BOTH, expand=True)

        for tag, bg, fg in [("add", "#163028", "#5ae0a0"),
                             ("rem", "#301616", "#f08080"),
                             ("chg", "#2e2a10", "#e8c55b")]:
            self.pv.tag_configure(tag, background=bg, foreground=fg)
        self.pv.tag_configure("hdr", foreground=C.ACCENT,
                              font=("Consolas", 11, "bold"))
        self.pv.tag_configure("lnum", foreground=C.DIM)
        pw.add(pf, weight=2)

        self.tv.bind("<Double-1>", lambda _: self._preview())
        self.tv.bind("<Button-3>", self._rclick)

    # ─── 状态栏 ───
    def _statusbar(self):
        sb = Frame(self.root, bg=C.SURFACE, height=32)
        sb.pack(fill=X)
        sb.pack_propagate(False)
        self.st_lbl = Label(sb, text="就绪", bg=C.SURFACE, fg=C.DIM,
                            font=("Segoe UI", 9), anchor=W)
        self.st_lbl.pack(side=LEFT, padx=16)
        self.cnt_lbl = Label(sb, text="", bg=C.SURFACE, fg=C.DIM,
                             font=("Segoe UI", 9))
        self.cnt_lbl.pack(side=RIGHT, padx=16)
        self.pf = Frame(sb, bg=C.SURFACE)
        self.pv_bar = DoubleVar()
        self.bar = ttk.Progressbar(self.pf, variable=self.pv_bar,
                                   style="TProgressbar", mode="determinate")
        self.bar.pack(fill=X, padx=16, pady=2)

    # ─── 右键菜单 ───
    def _context_menu(self):
        m = Menu(self.root, tearoff=0, bg=C.SURFACE2, fg=C.TEXT,
                 activebackground=C.ACCENT, activeforeground="white",
                 font=("Segoe UI", 10))
        m.add_command(label="查看差异", command=self._preview)
        m.add_command(label="在资源管理器中打开(左)",
                      command=lambda: self._explorer("l"))
        m.add_command(label="在资源管理器中打开(右)",
                      command=lambda: self._explorer("r"))
        m.add_separator()
        m.add_command(label="复制到右侧 →",
                      command=lambda: self._quick_copy("l2r"))
        m.add_command(label="← 复制到左侧",
                      command=lambda: self._quick_copy("r2l"))
        self._ctx = m

    def _keybinds(self):
        self.root.bind("<F5>", lambda _: self._go())

    # ═══════════════ 排序逻辑 ═══════════════
    def _sort_by(self, col):
        if self._sort_col == col:
            self._sort_asc = not self._sort_asc
        else:
            self._sort_col = col
            self._sort_asc = True
        self._update_headings()
        self._refilter()
        self._save_config()

    def _update_headings(self):
        for col_id, base in self._HEADINGS.items():
            if col_id == self._sort_col:
                arrow = "  ▲" if self._sort_asc else "  ▼"
                self.tv.heading(col_id, text=base + arrow)
            else:
                self.tv.heading(col_id, text=base)

    def _sort_results(self, items):
        if not self._sort_col:
            return items
        col = self._sort_col
        asc = self._sort_asc

        def key(r):
            if col == "#0":
                return (r.name.lower(),)
            elif col == "st":
                return (STATUS_ORDER.get(r.status, 99),)
            elif col == "ls":
                return (r.size("l") is None, r.size("l") or 0)
            elif col == "rs":
                return (r.size("r") is None, r.size("r") or 0)
            elif col == "lm":
                return (r.mtime("l") is None, r.mtime("l") or 0)
            elif col == "rm":
                return (r.mtime("r") is None, r.mtime("r") or 0)
            return (0,)

        return sorted(items, key=key, reverse=not asc)

    # ═══════════════ 操作逻辑 ═══════════════
    def _pick(self, side):
        title = "选择" + ("左" if side == "l" else "右") + "侧文件夹"
        p = filedialog.askdirectory(title=title, mustexist=True)
        if p:
            if side == "l":
                self.lv.set(p)
            else:
                self.rv.set(p)
            self._save_config()

    def _swap(self):
        a, b = self.lv.get(), self.rv.get()
        self.lv.set(b)
        self.rv.set(a)
        self._save_config()

    def _go(self):
        ld = self.lv.get().strip()
        rd = self.rv.get().strip()
        if not ld or not rd:
            messagebox.showwarning("提示", "请先点击「浏览」选择左右两侧文件夹")
            return
        if not os.path.isdir(ld):
            messagebox.showerror("错误", f"左侧路径不存在:\n{ld}")
            return
        if not os.path.isdir(rd):
            messagebox.showerror("错误", f"右侧路径不存在:\n{rd}")
            return
        if self.busy:
            self.engine.stop()
            self.busy = False
            self.go_btn.config(text="开始对比", bg=C.ACCENT)
            self.st_lbl.config(text="已取消")
            self.pf.pack_forget()
            return

        for item in self.tv.get_children():
            self.tv.delete(item)
        self._map.clear()
        self.results.clear()
        self.busy = True
        self.go_btn.config(text="停止", bg=C.RED)
        self.st_lbl.config(text="正在对比…")
        self.pf.pack(fill=X)
        self.pv_bar.set(0)
        self._save_config()

        def work():
            try:
                res = self.engine.compare(ld, rd, self._prog)
                self.root.after(0, self._done, res)
            except Exception as ex:
                self.root.after(0, self._err, str(ex))

        threading.Thread(target=work, daemon=True).start()

    def _prog(self, cur, tot, name):
        self.root.after(0, self._prog_ui, cur, tot)

    def _prog_ui(self, cur, tot):
        self.pv_bar.set(cur / tot * 100)
        self.st_lbl.config(text=f"正在对比: {cur}/{tot}")

    def _done(self, res):
        self.busy = False
        self.go_btn.config(text="开始对比", bg=C.ACCENT)
        self.pf.pack_forget()
        self.results = res
        self._refilter()
        s = sum(1 for r in res if r.status == SAME)
        d = sum(1 for r in res if r.status == DIFF)
        lo = sum(1 for r in res if r.status == LONLY)
        ro = sum(1 for r in res if r.status == RONLY)
        self.st_lbl.config(
            text=f"完成 — 相同 {s}  不同 {d}  仅左 {lo}  仅右 {ro}")
        self.cnt_lbl.config(text=f"共 {len(res)} 项")

    def _err(self, msg):
        self.busy = False
        self.go_btn.config(text="开始对比", bg=C.ACCENT)
        self.pf.pack_forget()
        self.st_lbl.config(text="出错")
        messagebox.showerror("错误", msg)

    # ─── 树形列表填充 ───
    def _refilter(self):
        for item in self.tv.get_children():
            self.tv.delete(item)
        self._map.clear()
        pat = self.flt.get().strip() or "*"

        filtered = []
        for r in self.results:
            if self.hide_same.get() and r.status == SAME:
                continue
            if self.hide_dir.get() and r.is_dir:
                continue
            if pat != "*" and not fnmatch.fnmatch(r.name, pat):
                continue
            filtered.append(r)

        filtered = self._sort_results(filtered)

        for r in filtered:
            self._add(r)

        cnt = len(self.tv.get_children())
        self.cnt_lbl.config(text=f"显示 {cnt} / {len(self.results)} 项")

    def _add(self, r):
        smap = {
            SAME:  ("相同", "same"),
            DIFF:  ("不同", "diff"),
            LONLY: ("仅左", "left"),
            RONLY: ("仅右", "right"),
            ERROR: ("错误", "err"),
        }
        st, tag = smap.get(r.status, ("?", ""))
        iid = self.tv.insert(
            "", END, text="  " + r.name,
            values=(st, fmt_size(r.size("l")), fmt_size(r.size("r")),
                    fmt_time(r.mtime("l")), fmt_time(r.mtime("r"))),
            tags=(tag,))
        self._map[iid] = r

    # ─── 预览差异 ───
    def _preview(self):
        sel = self._sel()
        if not sel:
            return
        r = sel[0]
        lp = os.path.join(self.lv.get(), r.rel) if (r.li and not r.li.get("d")) else None
        rp = os.path.join(self.rv.get(), r.rel) if (r.ri and not r.ri.get("d")) else None
        self.pv.config(state=NORMAL)
        self.pv.delete("1.0", END)

        sm = {
            SAME: "文件完全相同",
            DIFF: "文件内容不同",
            LONLY: "仅存在于左侧",
            RONLY: "仅存在于右侧",
        }
        self.pv_info.config(text=f"{r.name} — {sm.get(r.status, '')}")

        lt = read_text(lp) if lp else None
        rt = read_text(rp) if rp else None

        if lt is not None and rt is not None:
            diff = list(difflib.unified_diff(
                lt, rt,
                fromfile="左: " + r.name,
                tofile="右: " + r.name,
                lineterm=""))
            if not diff:
                self.pv.insert(END, "  文件完全相同\n", "hdr")
            else:
                for line in diff:
                    if line.startswith("+++") or line.startswith("---"):
                        self.pv.insert(END, line + "\n", "hdr")
                    elif line.startswith("@@"):
                        self.pv.insert(END, line + "\n", "chg")
                    elif line.startswith("+"):
                        self.pv.insert(END, line + "\n", "add")
                    elif line.startswith("-"):
                        self.pv.insert(END, line + "\n", "rem")
                    else:
                        self.pv.insert(END, line + "\n")
        elif lt is not None:
            self.pv.insert(END, f"=== 仅左侧文件 ({len(lt)} 行) ===\n", "hdr")
            for i, line in enumerate(lt):
                self.pv.insert(END, f"{i + 1:>5}  ", "lnum")
                self.pv.insert(END, line)
        elif rt is not None:
            self.pv.insert(END, f"=== 仅右侧文件 ({len(rt)} 行) ===\n", "hdr")
            for i, line in enumerate(rt):
                self.pv.insert(END, f"{i + 1:>5}  ", "lnum")
                self.pv.insert(END, line)
        else:
            self.pv.insert(END, "(二进制文件或文件不存在)\n", "hdr")
        self.pv.config(state=DISABLED)

    def _sel(self):
        out = []
        for iid in self.tv.selection():
            if iid in self._map:
                out.append(self._map[iid])
        return out

    def _rclick(self, e):
        iid = self.tv.identify_row(e.y)
        if iid:
            self.tv.selection_set(iid)
        self._ctx.post(e.x_root, e.y_root)

    def _explorer(self, side):
        sel = self._sel()
        if not sel:
            return
        base = self.lv.get() if side == "l" else self.rv.get()
        p = os.path.join(base, sel[0].rel)
        if os.path.exists(p):
            os.startfile(p)
        else:
            d = os.path.dirname(p)
            if os.path.isdir(d):
                os.startfile(d)

    # ─── 同步 ───
    def _sync_sel(self):
        sel = self._sel()
        if not sel:
            messagebox.showinfo("提示", "请先在列表中选择要同步的文件")
            return
        dlg = SyncDlg(self.root, sel)
        self.root.wait_window(dlg)
        if not dlg.result:
            return
        self._run_sync(sel, dlg.result)

    def _quick_copy(self, direction):
        sel = self._sel()
        if not sel:
            return
        ok = 0
        for r in sel:
            if r.is_dir:
                continue
            try:
                if direction == "l2r":
                    s = os.path.join(self.lv.get(), r.rel)
                    d = os.path.join(self.rv.get(), r.rel)
                else:
                    s = os.path.join(self.rv.get(), r.rel)
                    d = os.path.join(self.lv.get(), r.rel)
                if os.path.exists(s):
                    os.makedirs(os.path.dirname(d), exist_ok=True)
                    shutil.copy2(s, d)
                    ok += 1
            except Exception:
                pass
        self.st_lbl.config(text=f"已复制 {ok} 个文件")
        self._go()

    def _run_sync(self, items, mode):
        ld = self.lv.get()
        rd = self.rv.get()
        ok = 0
        err = 0
        total = len(items)
        self.pf.pack(fill=X)
        self.pv_bar.set(0)
        for i, r in enumerate(items):
            if r.is_dir:
                continue
            try:
                if mode == "l2r":
                    s = os.path.join(ld, r.rel)
                    d = os.path.join(rd, r.rel)
                    if os.path.exists(s):
                        os.makedirs(os.path.dirname(d), exist_ok=True)
                        shutil.copy2(s, d)
                        ok += 1
                elif mode == "r2l":
                    s = os.path.join(rd, r.rel)
                    d = os.path.join(ld, r.rel)
                    if os.path.exists(s):
                        os.makedirs(os.path.dirname(d), exist_ok=True)
                        shutil.copy2(s, d)
                        ok += 1
                elif mode == "mirror":
                    if r.status in (LONLY, DIFF):
                        s = os.path.join(ld, r.rel)
                        d = os.path.join(rd, r.rel)
                        if os.path.exists(s):
                            os.makedirs(os.path.dirname(d), exist_ok=True)
                            shutil.copy2(s, d)
                            ok += 1
                    elif r.status == RONLY:
                        d = os.path.join(rd, r.rel)
                        if os.path.exists(d):
                            if os.path.isfile(d):
                                os.remove(d)
                            else:
                                shutil.rmtree(d)
                            ok += 1
            except Exception:
                err += 1
            self.pv_bar.set((i + 1) / total * 100)
            self.st_lbl.config(text=f"同步中: {i + 1}/{total}")
            self.root.update_idletasks()
        self.pf.pack_forget()
        msg = f"同步完成\n成功: {ok}"
        if err:
            msg += f"\n失败: {err}"
        messagebox.showinfo("同步结果", msg)
        self.st_lbl.config(text=f"同步完成 — 成功 {ok}, 失败 {err}")
        self._go()


# ═══════════════════════ 入口 ═════════════════════════
def main():
    try:
        from ctypes import windll
        windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass

    root = Tk()
    try:
        root.iconbitmap(default="")
    except Exception:
        pass
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()