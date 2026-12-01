"""Windows Notch-targeted live hover overlay.

This phase recognizes the actual Notch process (including NotchIndie.exe)
and follows the pointer. OCR/text-to-term matching is the next phase.
"""
import ctypes
import os
import tkinter as tk
from pathlib import Path

if os.name == "nt":
    from ctypes import wintypes


class LiveHoverOverlay:
    POLL_MS = 75
    NOTCH_PROCESS_NAMES = {"notch.exe", "notchindie.exe", "notchvfx.exe"}

    def __init__(self, owner, on_status=None):
        self.owner = owner
        self.on_status = on_status or (lambda _message: None)
        self.enabled = False
        self.after_id = None
        self.last_target = None
        self.user32 = ctypes.windll.user32 if os.name == "nt" else None

        self.window = tk.Toplevel(owner)
        self.window.withdraw()
        self.window.overrideredirect(True)
        self.window.attributes("-topmost", True)
        self.window.configure(bg="#17232a")
        frame = tk.Frame(self.window, bg="#17232a", padx=12, pady=8,
                         highlightthickness=1, highlightbackground="#5c8c80")
        frame.pack()
        tk.Label(frame, text="NOTCH CN / LIVE HOVER",
                 bg="#17232a", fg="#8fc8b8",
                 font=("Segoe UI", 8, "bold"), anchor="w").pack(fill="x")
        self.message = tk.Label(frame, text="Notch 窗口已识别",
                                bg="#17232a", fg="#f0f5f5",
                                font=("Microsoft YaHei UI", 10), anchor="w")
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
        self.user32.GetWindowLongW.restype = ctypes.c_long
        style = self.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        self.user32.SetWindowLongW(
            hwnd, GWL_EXSTYLE,
            style | WS_EX_TRANSPARENT | WS_EX_LAYERED |
            WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE
        )
        self.user32.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 0x0001 | 0x0010 | 0x0020)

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
        self.user32.GetWindowThreadProcessId.argtypes = [
            wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        self.user32.GetWindowThreadProcessId.restype = wintypes.DWORD
        hwnd = self.user32.WindowFromPoint(point)
        if not hwnd:
            return None
        hwnd = self.user32.GetAncestor(hwnd, 2) or hwnd
        pid = wintypes.DWORD()
        self.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if not pid.value:
            return None
        kernel = ctypes.windll.kernel32
        kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel.OpenProcess.restype = wintypes.HANDLE
        handle = kernel.OpenProcess(0x1000, False, pid.value)
        if not handle:
            return None
        try:
            size = wintypes.DWORD(32768)
            buf = ctypes.create_unicode_buffer(size.value)
            kernel.QueryFullProcessImageNameW.argtypes = [
                wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                ctypes.POINTER(wintypes.DWORD)]
            kernel.QueryFullProcessImageNameW.restype = wintypes.BOOL
            if not kernel.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
                return None
            return Path(buf.value).name.lower(), point.x, point.y
        finally:
            kernel.CloseHandle(handle)

    def start(self):
        if os.name != "nt":
            self.on_status("实时悬停目前仅支持 Windows。")
            return
        if self.enabled:
            return
        self.enabled = True
        self.last_target = None
        self.on_status("实时悬停已开启：请将鼠标移到 Notch 窗口。")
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
        self.stop() if self.enabled else self.start()

    def _poll(self):
        self.after_id = None
        if not self.enabled:
            return
        try:
            result = self._window_under_cursor()
            if result and result[0] in self.NOTCH_PROCESS_NAMES:
                _exe, x, y = result
                self.message.configure(text="已定位 Notch · 下一步接入英文识别")
                self.window.geometry(f"+{x + 20}+{y + 22}")
                if not self.window.winfo_viewable():
                    self.window.deiconify()
                if self.last_target != "notch":
                    self.on_status("已识别 NotchIndie.exe 窗口；当前为定位测试，尚未识别具体文字。")
                self.last_target = "notch"
            else:
                if self.window.winfo_viewable():
                    self.window.withdraw()
                if self.last_target != "outside":
                    self.on_status("实时悬停已开启：鼠标移入 Notch 窗口后显示。")
                self.last_target = "outside"
        except Exception as exc:
            self.window.withdraw()
            self.on_status(f"悬停检测错误：{type(exc).__name__}: {exc}")
        self.after_id = self.owner.after(self.POLL_MS, self._poll)

    def destroy(self):
        self.stop()
        try:
            self.window.destroy()
        except tk.TclError:
            pass
