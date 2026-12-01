"""Diagnostic live-hover overlay.

This build intentionally shows the foreground process and window title under
the cursor. It verifies Win32 hit-testing before enabling OCR/translation.
"""
import ctypes
import os
import tkinter as tk
from pathlib import Path

if os.name == "nt":
    from ctypes import wintypes


class LiveHoverOverlay:
    POLL_MS = 100

    def __init__(self, owner, on_status=None):
        self.owner = owner
        self.on_status = on_status or (lambda _message: None)
        self.enabled = False
        self.after_id = None
        self.last_signature = None
        self.user32 = ctypes.windll.user32 if os.name == "nt" else None

        self.window = tk.Toplevel(owner)
        self.window.withdraw()
        self.window.overrideredirect(True)
        self.window.attributes("-topmost", True)
        self.window.configure(bg="#17232a")
        frame = tk.Frame(self.window, bg="#17232a", padx=12, pady=9,
                         highlightthickness=1, highlightbackground="#5c8c80")
        frame.pack()
        tk.Label(frame, text="NOTCH CN / LIVE HOVER DIAGNOSTIC",
                 bg="#17232a", fg="#8fc8b8",
                 font=("Segoe UI", 8, "bold"), anchor="w").pack(fill="x")
        self.message = tk.Label(frame, text="等待鼠标位置……",
                                bg="#f0f5f5", fg="#17232a",
                                font=("Microsoft YaHei UI", 10), justify="left",
                                anchor="w", padx=7, pady=5, wraplength=420)
        self.message.pack(fill="x", pady=(5, 0))

    def _window_under_cursor(self):
        class POINT(ctypes.Structure):
            _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]
        point = POINT()
        if not self.user32.GetCursorPos(ctypes.byref(point)):
            raise OSError("GetCursorPos failed")
        self.user32.WindowFromPoint.argtypes = [POINT]
        self.user32.WindowFromPoint.restype = wintypes.HWND
        self.user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
        self.user32.GetAncestor.restype = wintypes.HWND
        self.user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        self.user32.GetWindowThreadProcessId.restype = wintypes.DWORD
        hwnd = self.user32.WindowFromPoint(point)
        if not hwnd:
            return ("<no window>", "", point.x, point.y)
        hwnd = self.user32.GetAncestor(hwnd, 2) or hwnd
        pid = wintypes.DWORD()
        self.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        title_buf = ctypes.create_unicode_buffer(512)
        self.user32.GetWindowTextW(hwnd, title_buf, 512)
        exe = "<process unavailable>"
        if pid.value:
            kernel = ctypes.windll.kernel32
            kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
            kernel.OpenProcess.restype = wintypes.HANDLE
            handle = kernel.OpenProcess(0x1000, False, pid.value)
            if handle:
                try:
                    size = wintypes.DWORD(32768)
                    buf = ctypes.create_unicode_buffer(size.value)
                    kernel.QueryFullProcessImageNameW.argtypes = [
                        wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                        ctypes.POINTER(wintypes.DWORD)]
                    kernel.QueryFullProcessImageNameW.restype = wintypes.BOOL
                    if kernel.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
                        exe = Path(buf.value).name
                finally:
                    kernel.CloseHandle(handle)
        return (exe, title_buf.value or "<untitled window>", point.x, point.y)

    def start(self):
        if os.name != "nt":
            self.on_status("实时悬停诊断仅支持 Windows。")
            return
        if self.enabled:
            return
        self.enabled = True
        self.last_signature = None
        self.on_status("诊断已开启：请把鼠标移到 Notch 窗口，提示框会显示实际进程名和窗口标题。")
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
        self.on_status("实时悬停诊断已关闭。")

    def toggle(self):
        self.stop() if self.enabled else self.start()

    def _poll(self):
        self.after_id = None
        if not self.enabled:
            return
        try:
            exe, title, x, y = self._window_under_cursor()
            # Hide the diagnostic tooltip while the pointer is over the companion itself.
            if exe.lower() == Path(os.sys.executable).name.lower():
                self.window.withdraw()
            else:
                self.message.configure(text=f"进程：{exe}\\n窗口：{title}")
                self.window.geometry(f"+{x + 20}+{y + 22}")
                if not self.window.winfo_viewable():
                    self.window.deiconify()
                signature = (exe, title)
                if signature != self.last_signature:
                    self.last_signature = signature
                    self.on_status(f"鼠标下方窗口：{exe} | {title[:70]}")
        except Exception as exc:
            self.on_status(f"悬停诊断错误：{type(exc).__name__}: {exc}")
            self.window.withdraw()
        self.after_id = self.owner.after(self.POLL_MS, self._poll)

    def destroy(self):
        self.stop()
        try:
            self.window.destroy()
        except tk.TclError:
            pass
