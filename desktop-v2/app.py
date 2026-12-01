import csv
import ctypes
import json
import os
import shutil
import subprocess
import tempfile
import urllib.request
import ctypes.wintypes
import sys
import threading
import tkinter as tk
from tkinter import ttk
from pathlib import Path

from live_hover import LiveHoverOverlay
from ecdict_dictionary import ECDict

APP_NAME = "Notch CN Companion"
CSV_NAME = "Notch_CN_Companion_Glossary_V1.2.csv"
WM_HOTKEY = 0x0312
WM_QUIT = 0x0012
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
VK_SPACE = 0x20
HOTKEY_ID = 0x4E43
GITHUB_VERSION_URL = "https://raw.githubusercontent.com/KIAkio/Notch-CN-Companion/main/desktop-v2/VERSION"
GITHUB_ZIP_URL = "https://codeload.github.com/KIAkio/Notch-CN-Companion/zip/refs/heads/main"

def app_root():
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent

def find_csv():
    base = app_root()
    roots = [base, base.parent]
    if hasattr(sys, "_MEIPASS"):
        roots.append(Path(sys._MEIPASS))
    for root in roots:
        for candidate in (root / "docs" / "glossary" / CSV_NAME,
                          root / "data" / CSV_NAME, root / CSV_NAME):
            if candidate.exists():
                return candidate
    return None

def load_terms():
    path = find_csv()
    if not path:
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    return [{
        "module": (r.get("模块") or "").strip(),
        "english": (r.get("英文原文") or "").strip(),
        "chinese": (r.get("中文译名") or "").strip(),
        "description": (r.get("用途说明") or "").strip(),
    } for r in rows]

class Companion:
    def __init__(self, root):
        self.root = root
        self.terms = load_terms()
        self.filtered = []
        self.hotkey_thread_id = 0
        self.hotkey_ready = threading.Event()
        self.hotkey_mode = None
        self.tooltip = None
        self.tooltip_after_id = None
        self.hover_iid = None
        self.update_busy = False
        self.root.title(APP_NAME + " · V2.4.1")
        self.root.geometry("760x590")
        self.root.minsize(650, 500)
        self.root.configure(bg="#11171c")
        self.root.attributes("-topmost", True)
        try:
            self.root.attributes("-alpha", 0.98)
        except tk.TclError:
            pass
        self.build_ui()
        self.ecdict = ECDict(app_root(), lambda message: self.root.after(0, lambda msg=message: self.set_status(msg)))
        self.ecdict_ready = False
        threading.Thread(target=self.prepare_ecdict, daemon=True).start()
        self.live_hover = LiveHoverOverlay(self.root, self.set_status, self.lookup_hover_term)
        self.live_hover_button.configure(command=self.toggle_live_hover)
        self.start_hotkey()
        self.refresh()
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.after(1400, lambda: self.check_updates(manual=False))

    def build_ui(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TFrame", background="#11171c")
        style.configure("TLabel", background="#11171c", foreground="#e8eef1", font=("Microsoft YaHei UI", 10))
        style.configure("Muted.TLabel", background="#11171c", foreground="#91a1aa", font=("Microsoft YaHei UI", 9))
        style.configure("Title.TLabel", background="#11171c", foreground="#d7eee7", font=("Microsoft YaHei UI", 18, "bold"))
        style.configure("TButton", background="#26343c", foreground="#e8eef1", borderwidth=0, padding=7)
        style.map("TButton", background=[("active", "#354a54")])
        style.configure("TEntry", fieldbackground="#202a31", foreground="#f1f5f6", insertcolor="#ffffff")
        style.configure("TCombobox", fieldbackground="#202a31", background="#26343c", foreground="#f1f5f6")
        style.configure("Treeview", background="#182128", fieldbackground="#182128", foreground="#e8eef1", rowheight=29, borderwidth=0)
        style.configure("Treeview.Heading", background="#26343c", foreground="#bfe0d6", font=("Microsoft YaHei UI", 9, "bold"))
        style.map("Treeview", background=[("selected", "#31564f")], foreground=[("selected", "#ffffff")])

        outer = ttk.Frame(self.root, padding=18)
        outer.pack(fill="both", expand=True)
        top = ttk.Frame(outer)
        top.pack(fill="x")
        ttk.Label(top, text="NOTCH CN", style="Title.TLabel").pack(side="left")
        ttk.Label(top, text="COMPANION  /  V2.4.1", style="Muted.TLabel").pack(side="left", padx=12, pady=(7, 0))
        self.update_button = ttk.Button(top, text="检查更新", command=lambda: self.check_updates(manual=True))
        self.update_button.pack(side="right", padx=(0, 8))
        self.live_hover_button = ttk.Button(top, text="开启实时悬停")
        self.live_hover_button.pack(side="right", padx=(0, 8))
        ttk.Button(top, text="隐藏  ×", command=self.hide).pack(side="right")
        ttk.Label(outer, text="中文在前 · English 原名保留 · 离线术语库", style="Muted.TLabel").pack(anchor="w", pady=(3, 14))

        controls = ttk.Frame(outer)
        controls.pack(fill="x", pady=(0, 10))
        self.query = tk.StringVar()
        self.search = ttk.Entry(controls, textvariable=self.query)
        self.search.pack(side="left", fill="x", expand=True, ipady=7)
        self.search.bind("<KeyRelease>", lambda _e: self.refresh())
        self.search.bind("<Return>", lambda _e: self.focus_first())
        self.category = tk.StringVar(value="全部模块")
        self.combo = ttk.Combobox(controls, textvariable=self.category, state="readonly", width=19)
        categories = sorted({t["module"] for t in self.terms if t["module"]})
        self.combo["values"] = ["全部模块"] + categories
        self.combo.pack(side="left", padx=(9, 0), ipady=5)
        self.combo.bind("<<ComboboxSelected>>", lambda _e: self.refresh())

        self.count = ttk.Label(outer, text="", style="Muted.TLabel")
        self.count.pack(anchor="w", pady=(0, 7))
        self.table = ttk.Treeview(outer, columns=("chinese", "english", "module"), show="headings", selectmode="browse")
        self.table.heading("chinese", text="中文")
        self.table.heading("english", text="English")
        self.table.heading("module", text="模块")
        self.table.column("chinese", width=155, anchor="w")
        self.table.column("english", width=250, anchor="w")
        self.table.column("module", width=145, anchor="w")
        self.table.pack(fill="both", expand=True)
        self.table.bind("<<TreeviewSelect>>", self.show_detail)
        self.table.bind("<Motion>", self.on_table_motion)
        self.table.bind("<Leave>", self.hide_tooltip)

        detail = tk.Frame(outer, bg="#202a31", padx=14, pady=12)
        detail.pack(fill="x", pady=(12, 0))
        self.detail_cn = tk.Label(detail, text="选择一个词条查看解释", bg="#202a31", fg="#eaf5f1",
                                  font=("Microsoft YaHei UI", 16, "bold"), anchor="w")
        self.detail_cn.pack(fill="x")
        self.detail_en = tk.Label(detail, text="", bg="#202a31", fg="#91c9bd",
                                  font=("Segoe UI", 10), anchor="w")
        self.detail_en.pack(fill="x", pady=(2, 7))
        self.detail_desc = tk.Label(detail, text="搜索中文或英文，例如：聚光灯、Brightness、Position。",
                                    bg="#202a31", fg="#c4d0d6", font=("Microsoft YaHei UI", 10),
                                    justify="left", anchor="w", wraplength=690)
        self.detail_desc.pack(fill="x")
        self.status = ttk.Label(outer, text="", style="Muted.TLabel")
        self.status.pack(anchor="w", pady=(10, 0))
        if self.terms:
            self.status.configure(text=f"已载入 {len(self.terms)} 条术语 · 窗口置顶")
        else:
            self.status.configure(text="未找到词库 CSV。请确认 docs/glossary 文件夹与程序位于同一目录。")


    def lookup_hover_term(self, raw_text):
        import re
        text_value = (raw_text or "").strip()
        if not text_value:
            return None
        lowered = text_value.casefold()
        matches = []
        for term in self.terms:
            english = term.get("english", "").strip()
            key = english.casefold()
            if key and (lowered == key or key in lowered):
                matches.append((len(key), term))
        if matches:
            return max(matches, key=lambda item: item[0])[1]
        tokens = re.findall(r"[A-Za-z][A-Za-z0-9 _-]{1,48}", text_value)
        for token in sorted(tokens, key=len, reverse=True):
            token = token.strip(" _-")
            if not token:
                continue
            for term in self.terms:
                if term.get("english", "").casefold() == token.casefold():
                    return term
            if self.ecdict_ready:
                try:
                    found = self.ecdict.search(token, limit=8)
                    exact = next((item for item in found
                                  if item.get("english", "").casefold() == token.casefold()), None)
                    if exact:
                        return exact
                except Exception:
                    pass
        return None

    def prepare_ecdict(self):
        try:
            self.ecdict.prepare()
            self.ecdict_ready = True
            self.root.after(0, self.refresh)
        except Exception as exc:
            self.root.after(0, lambda msg=str(exc): self.set_status(
                f"通用词典初始化失败：{msg}；Notch 专业词库仍可正常使用。"))

    def on_table_motion(self, event):
        iid = self.table.identify_row(event.y)
        if not iid:
            self.hide_tooltip()
            return
        if iid == self.hover_iid:
            return
        self.hide_tooltip()
        self.hover_iid = iid
        self.tooltip_after_id = self.root.after(
            350, lambda row_id=iid, x=event.x_root, y=event.y_root: self.show_tooltip(row_id, x, y)
        )

    def show_tooltip(self, iid, x, y):
        self.tooltip_after_id = None
        if iid != self.hover_iid or not self.table.exists(iid):
            return
        try:
            index = int(iid)
            term = self.filtered[index]
        except (ValueError, IndexError):
            return
        tip = tk.Toplevel(self.root)
        tip.wm_overrideredirect(True)
        tip.attributes("-topmost", True)
        frame = tk.Frame(tip, bg="#202a31", padx=12, pady=9,
                         highlightthickness=1, highlightbackground="#52766f")
        frame.pack()
        tk.Label(frame, text=term["chinese"], bg="#202a31", fg="#eaf5f1",
                 font=("Microsoft YaHei UI", 11, "bold"), anchor="w").pack(fill="x")
        tk.Label(frame, text=term["english"], bg="#202a31", fg="#91c9bd",
                 font=("Segoe UI", 9), anchor="w").pack(fill="x", pady=(1, 5))
        tk.Label(frame, text=term["description"] or "暂无用途说明",
                 bg="#202a31", fg="#d1dbe0", font=("Microsoft YaHei UI", 9),
                 justify="left", anchor="w", wraplength=340).pack(fill="x")
        tk.Label(frame, text=f"模块：{term['module']}", bg="#202a31", fg="#91a1aa",
                 font=("Microsoft YaHei UI", 8), anchor="w").pack(fill="x", pady=(5, 0))
        tip.geometry(f"+{x + 16}+{y + 18}")
        self.tooltip = tip

    def hide_tooltip(self, _event=None):
        self.hover_iid = None
        if self.tooltip_after_id:
            try:
                self.root.after_cancel(self.tooltip_after_id)
            except tk.TclError:
                pass
            self.tooltip_after_id = None
        if self.tooltip:
            try:
                self.tooltip.destroy()
            except tk.TclError:
                pass
            self.tooltip = None

    def refresh(self):
        self.hide_tooltip()
        q = self.query.get().strip().casefold()
        category = self.category.get()
        rows = [t for t in self.terms
                if (category == "全部模块" or t["module"] == category)
                and (not q or q in " ".join(t.values()).casefold())]
        specialist_count = len(rows)
        if q and category == "全部模块" and self.ecdict_ready:
            existing = {t["english"].casefold() for t in rows}
            try:
                for term in self.ecdict.search(self.query.get().strip(), limit=35):
                    if term["english"].casefold() not in existing:
                        rows.append(term)
                        existing.add(term["english"].casefold())
            except Exception as exc:
                self.set_status(f"ECDICT 查询暂不可用：{exc}")
        self.filtered = rows
        self.table.delete(*self.table.get_children())
        for i, term in enumerate(rows):
            self.table.insert("", "end", iid=str(i),
                              values=(term["chinese"], term["english"], term["module"]))
        general_count = len(rows) - specialist_count
        if q and general_count:
            self.count.configure(text=f"专业术语 {specialist_count} 条 · ECDICT 通用词典 {general_count} 条")
        elif q and self.ecdict_ready and category == "全部模块":
            self.count.configure(text=f"专业术语 {specialist_count} 条 · ECDICT 暂无其他匹配")
        else:
            self.count.configure(text=f"显示 {len(rows)} / {len(self.terms)} 条专业术语")
        if rows:
            first = self.table.get_children()[0]
            self.table.selection_set(first)
            self.table.focus(first)
            self.set_detail(rows[0])
        else:
            self.set_detail(None)

    def focus_first(self):
        children = self.table.get_children()
        if children:
            self.table.selection_set(children[0])
            self.table.focus(children[0])
            self.table.focus_set()

    def set_detail(self, term):
        if not term:
            self.detail_cn.configure(text="没有找到匹配词条")
            self.detail_en.configure(text="")
            self.detail_desc.configure(text="试试其他中文或英文关键词。")
        else:
            self.detail_cn.configure(text=term["chinese"])
            self.detail_en.configure(text=term["english"])
            self.detail_desc.configure(text=f"所属模块：{term['module']}\n{term['description']}")

    def show_detail(self, _event=None):
        selection = self.table.selection()
        if selection:
            index = int(selection[0])
            if 0 <= index < len(self.filtered):
                self.set_detail(self.filtered[index])


    def set_status(self, message):
        try:
            self.status.configure(text=message)
        except tk.TclError:
            pass

    def toggle_live_hover(self):
        self.live_hover.toggle()
        self.live_hover_button.configure(
            text="关闭实时悬停" if self.live_hover.enabled else "开启实时悬停"
        )

    def check_updates(self, manual=True):
        if self.update_busy:
            return
        if getattr(sys, "frozen", False):
            self.status.configure(text="当前为 EXE 打包版，自动更新暂未启用；请使用源码版更新。")
            return
        self.update_busy = True
        self.update_button.configure(state="disabled")
        self.status.configure(text="正在检查 GitHub 最新版本……")
        threading.Thread(target=self._check_updates_worker, args=(manual,), daemon=True).start()

    def _check_updates_worker(self, manual):
        archive_path = None
        try:
            version_request = urllib.request.Request(
                GITHUB_VERSION_URL + "?cache=" + str(int(__import__("time").time())),
                headers={"User-Agent": "Notch-CN-Companion-Updater", "Cache-Control": "no-cache"}
            )
            with urllib.request.urlopen(version_request, timeout=20) as response:
                latest_version = response.read().decode("utf-8-sig").strip()
            if not latest_version or len(latest_version) > 40:
                raise RuntimeError("远程版本文件无效")

            version_file = app_root() / "VERSION"
            current_version = version_file.read_text(encoding="utf-8-sig").strip() if version_file.exists() else ""
            if current_version == latest_version:
                self.root.after(0, lambda: self._update_check_done(
                    f"已是最新版本 V{latest_version}。", manual))
                return

            self.root.after(0, lambda: self.status.configure(
                text=f"发现新版本 V{latest_version}（当前 V{current_version or '未知'}），正在下载……"))
            with urllib.request.urlopen(GITHUB_ZIP_URL, timeout=60) as response:
                with tempfile.NamedTemporaryFile(prefix="notch_cn_update_", suffix=".zip", delete=False) as temp:
                    shutil.copyfileobj(response, temp)
                    archive_path = temp.name

            helper_source = app_root() / "updater.py"
            if not helper_source.exists():
                raise RuntimeError("缺少 updater.py，请先下载包含自动更新功能的完整项目。")
            helper_fd, helper_path = tempfile.mkstemp(prefix="notch_cn_updater_", suffix=".py")
            os.close(helper_fd)
            shutil.copy2(helper_source, helper_path)

            args = [
                sys.executable, helper_path,
                "--pid", str(os.getpid()),
                "--archive", archive_path,
                "--target", str(app_root()),
                "--version", latest_version,
            ]
            creationflags = 0
            if os.name == "nt":
                creationflags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) | getattr(subprocess, "DETACHED_PROCESS", 0)
            subprocess.Popen(args, cwd=str(app_root()), creationflags=creationflags)
            archive_path = None
            self.root.after(0, self._begin_update_shutdown)
        except Exception as exc:
            if archive_path:
                try:
                    os.remove(archive_path)
                except OSError:
                    pass
            message = f"更新检查失败：{exc}。程序仍可正常使用。"
            self.root.after(0, lambda msg=message: self._update_check_done(msg, manual))

    def _update_check_done(self, message, manual):
        self.update_busy = False
        self.update_button.configure(state="normal")
        self.status.configure(text=message)

    def _begin_update_shutdown(self):
        self.status.configure(text="更新包已下载，正在安全关闭并替换文件，随后自动重启……")
        self.root.after(350, self.close)

    def start_hotkey(self):
        if sys.platform != "win32":
            self.status.configure(text="全局快捷键仅在 Windows 上启用。")
            return
        threading.Thread(target=self.hotkey_loop, daemon=True).start()
        self.hotkey_ready.wait(timeout=2.0)
        if self.hotkey_mode:
            self.status.configure(text=f"已载入 {len(self.terms)} 条术语 · 置顶 · {self.hotkey_mode} 呼出/隐藏")
        else:
            self.status.configure(text="快捷键注册失败，可直接使用窗口按钮。")

    def hotkey_loop(self):
        user32 = ctypes.windll.user32
        self.hotkey_thread_id = ctypes.windll.kernel32.GetCurrentThreadId()
        if user32.RegisterHotKey(None, HOTKEY_ID, MOD_CONTROL | MOD_SHIFT, VK_SPACE):
            self.hotkey_mode = "Ctrl + Shift + Space"
        elif user32.RegisterHotKey(None, HOTKEY_ID, MOD_CONTROL | MOD_ALT, VK_SPACE):
            self.hotkey_mode = "Ctrl + Alt + Space"
        self.hotkey_ready.set()
        if not self.hotkey_mode:
            return
        msg = ctypes.wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == WM_HOTKEY:
                try:
                    self.root.after(0, self.toggle)
                except tk.TclError:
                    break
        user32.UnregisterHotKey(None, HOTKEY_ID)

    def toggle(self):
        if self.root.state() == "withdrawn":
            self.show()
        else:
            self.hide()

    def show(self):
        self.root.deiconify()
        self.root.attributes("-topmost", True)
        self.root.lift()
        self.search.focus_set()
        self.search.selection_range(0, tk.END)

    def hide(self):
        if self.hotkey_mode:
            self.root.withdraw()
        else:
            self.root.iconify()

    def close(self):
        if hasattr(self, 'live_hover'):
            self.live_hover.destroy()
        if hasattr(self, 'ecdict'):
            self.ecdict.close()
        if self.hotkey_thread_id:
            ctypes.windll.user32.PostThreadMessageW(self.hotkey_thread_id, WM_QUIT, 0, 0)
        self.root.destroy()

def main():
    root = tk.Tk()
    Companion(root)
    root.mainloop()

if __name__ == "__main__":
    main()
