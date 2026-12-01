"""Windows-only Notch window detector and click-through hover overlay.

Phase 1 deliberately validates window targeting and overlay placement only.
Text extraction/OCR is added in the next phase; this module never invents a
translation when no text has actually been recognized.
"""
import ctypes
import os
import tkinter as tk
from pathlib import Path

if os.name == "nt":
    from ctypes import wintypes


class LiveHoverOverlay:
    POLL_MS = 45
    NOTCH_PROCESS_NAMES = {"notch.exe"}

    def __init__(self, owner, on_status=None):
        self.owner = owner
        self.on_status = on_status or (lambda _message: None)
        self.enabled = False
        self.after_id = None
        self.last_target = None
        self._user32 = ctypes.windll.user32 if os.name == "nt" else None

        self.window = tk.Toplevel(owner)
        self.window.withdraw()
        self.window.overrideredirect(True)
        self.window.attributes("-topmost", True)
        self.window.configure(bg="#17232a")

        outer = tk.Frame(
            self.window, bg="#17232a", padx=12, pady=8,
            highlightthickness=1, highlightbackground="#5c8c80"
        )
        outer.pack()
        tk.Label(
            outer, text="NOTCH CN  /  LIVE HOVER",
            bg="#17232a", fg="#8fc8b8",
            font=("Segoe UI", 8, "bold"), anchor="w"
        ).pack(fill="x")
        self.message = tk.Label(
            outer, text="Notch 窗口已识别",
            bg="#17232a", fg="#f0f5f5",
            font=("Microsoft YaHei UI", 10), anchor="w"
        )
        self.message.pack(fill="x", pady=(3, 0))
        self.window.update_idletasks()
        self._make_click_through()

    def _make_click_through(self):
        if os.name != "nt":
            return
        hwnd = self.window.winfo_id()
        GWL_EXSTYLE = -20
        WS_EX_TRANSPARENT = 0x00000020
        WS_EX_LAYERED = 0x00080000
        WS_EX_TOOLWINDOW = 0x00000080
        WS_EX_NOACTIVATE = 0x08000000
        get_long = self._user32.GetWindowLongW
        get_long.restype = ctypes.c_long
        style = get_long(hwnd, GWL_EXSTYLE)
        self._user32.SetWindowLongW(
            hwnd, GWL_EXSTYLE,
            style | WS_EX_TRANSPARENT | WS_EX_LAYERED |
            WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE
        )
        HWND_TOPMOST = -1
        SWP_NOSIZE = 0x0001
        SWP_NOACTIVATE = 0x0010
        SWP_FRAMECHANGED = 0x0020
        self._user32.SetWindowPos(
            hwnd, HWND_TOPMOST, 0, 0, 0, 0,
            SWP_NOSIZE | SWP_NOACTIVATE | SWP_FRAMECHANGED
        )

    def _process_name_at_cursor(self):
        if os.name != "nt":
            return None
        class POINT(ctypes.Structure):
            _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]

        point = POINT()
        if not self._user32.GetCursorPos(ctypes.byref(point)):
            return None
        self._user32.WindowFromPoint.argtypes = [POINT]
        self._user32.WindowFromPoint.restype = wintypes.HWND
        self._user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
        self._user32.GetAncestor.restype = wintypes.HWND
        self._user32.GetWindowThreadProcessId.argtypes = [
            wintypes.HWND, ctypes.POINTER(wintypes.DWORD)
        ]
        self._user32.GetWindowThreadProcessId.restype = wintypes.DWORD
        hwnd = self._user32.WindowFromPoint(point)
        if not hwnd:
            return None
        GA_ROOT = 2
        hwnd = self._user32.GetAncestor(hwnd, GA_ROOT) or hwnd
        pid = wintypes.DWORD()
        self._user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if not pid.value:
            return None
        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        ctypes.windll.kernel32.OpenProcess.argtypes = [
            wintypes.DWORD, wintypes.BOOL, wintypes.DWORD
        ]
        ctypes.windll.kernel32.OpenProcess.restype = wintypes.HANDLE
        handle = ctypes.windll.kernel32.OpenProcess(
            PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value
        )
        if not handle:
            return None
        try:
            size = wintypes.DWORD(32768)
            buffer = ctypes.create_unicode_buffer(size.value)
            ctypes.windll.kernel32.QueryFullProcessImageNameW.argtypes = [
                wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                ctypes.POINTER(wintypes.DWORD)
            ]
            ctypes.windll.kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
            if not ctypes.windll.kernel32.QueryFullProcessImageNameW(
                handle, 0, buffer, ctypes.byref(size)
            ):
                return None
            return Path(buffer.value).name.lower(), point.x, point.y
        finally:
            ctypes.windll.kernel32.CloseHandle(handle)

    def start(self):
        if os.name != "nt":
            self.on_status("实时悬停目前仅支持 Windows。")
            return
        if self.enabled:
            return
        self.enabled = True
        self.last_target = None
        self.on_status("实时悬停已开启：请将鼠标移到 Notch 主窗口。")
        self._poll()

    def stop(self):
        self.enabled = False
        if self.after_id is not None:
            try:
                self.owner.after_cancel(self.after_id)
            except tk.TclError:
                pass
            self.after_id = None
        self.window.withdraw()
        self.last_target = None
        self.on_status("实时悬停已关闭。")

    def toggle(self):
        if self.enabled:
            self.stop()
        else:
            self.start()

    def _poll(self):
        self.after_id = None
        if not self.enabled:
            return
        try:
            result = self._process_name_at_cursor()
            if result and result[0] in self.NOTCH_PROCESS_NAMES:
                _name, x, y = result
                self.message.configure(text="Notch 窗口已识别 · 文字识别模块开发中")
                self.window.geometry(f"+{x + 22}+{y + 22}")
                if not self.window.winfo_viewable():
                    self.window.deiconify()
                self.last_target = "notch"
            else:
                if self.window.winfo_viewable():
                    self.window.withdraw()
                if self.last_target != "outside":
                    self.last_target = "outside"
                    self.on_status("实时悬停已开启：仅在 Notch 主窗口内显示。")
        except (OSError, tk.TclError):
            self.window.withdraw()
        self.after_id = self.owner.after(self.POLL_MS, self._poll)

    def destroy(self):
        self.stop()
        try:
            self.window.destroy()
        except tk.TclError:
            pass
