"""Live Notch hover helper.

Detects the Notch process, shows a click-through tooltip beside the cursor,
and attempts to read the pointed UI Automation element through pywinauto.
OCR fallback is intentionally not claimed yet.
"""
import ctypes
import os
import queue
import re
import threading
import tkinter as tk
from pathlib import Path

if os.name == "nt":
    from ctypes import wintypes

try:
    from pywinauto import Desktop
except Exception:
    Desktop = None


def clean_text(value):
    value = re.sub(r"\s+", " ", str(value or "")).strip()
    if len(value) > 180:
        value = value[:177] + "..."
    return value


class LiveHoverOverlay:
    POLL_MS = 100
    UIA_INTERVAL_MS = 450
    NOTCH_PROCESS_NAMES = {"notch.exe", "notchindie.exe", "notchvfx.exe"}

    def __init__(self, owner, on_status=None, lookup_callback=None):
        self.owner = owner
        self.on_status = on_status or (lambda _message: None)
        self.lookup_callback = lookup_callback
        self.enabled = False
        self.after_id = None
        self.last_target = None
        self.last_point = None
        self.last_uia_at = 0
        self.uia_busy = False
        self.result_queue = queue.Queue()
        self.user32 = ctypes.windll.user32 if os.name == "nt" else None
        self.current_text = ""

        self.window = tk.Toplevel(owner)
        self.window.withdraw()
        self.window.overrideredirect(True)
        self.window.attributes("-topmost", True)
        self.window.configure(bg="#17232a")
        frame = tk.Frame(self.window, bg="#17232a", padx=12, pady=8,
                         highlightthickness=1, highlightbackground="#5c8c80")
        frame.pack()
        tk.Label(frame, text="NOTCH CN / LIVE TRANSLATION",
                 bg="#17232a", fg="#8fc8b8",
                 font=("Segoe UI", 8, "bold"), anchor="w").pack(fill="x")
        self.message = tk.Label(frame, text="正在等待 Notch 指针位置……",
                                bg="#17232a", fg="#f0f5f5",
                                font=("Microsoft YaHei UI", 10), anchor="w",
                                justify="left", wraplength=360)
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

    @staticmethod
    def _read_uia(x, y):
        if Desktop is None:
            return {"text": "", "detail": "未安装 UI Automation 读取组件"}
        try:
            element = Desktop(backend="uia").from_point(x, y)
            info = element.element_info
            values = []
            for value in (
                getattr(info, "name", ""),
                getattr(info, "automation_id", ""),
            ):
                value = clean_text(value)
                if value and value not in values:
                    values.append(value)
            try:
                value = clean_text(element.iface_value.CurrentValue)
                if value and value not in values:
                    values.append(value)
            except Exception:
                pass
            try:
                value = clean_text(element.window_text())
                if value and value not in values:
                    values.append(value)
            except Exception:
                pass
            return {"text": " | ".join(values[:3]), "detail": ""}
        except Exception as exc:
            return {"text": "", "detail": type(exc).__name__}

    def _request_uia(self, x, y):
        if self.uia_busy:
            return
        self.uia_busy = True
        self.last_uia_at = __import__("time").monotonic()
        def worker():
            try:
                result = self._read_uia(x, y)
                self.result_queue.put((x, y, result))
            finally:
                self.uia_busy = False
        threading.Thread(target=worker, daemon=True).start()

    def _show_text(self, raw_text):
        self.current_text = raw_text
        if not raw_text:
            self.message.configure(text="已定位 Notch\n当前控件未提供可读取的文字（OCR 后备识别待接入）")
            return
        term = None
        if self.lookup_callback:
            try:
                term = self.lookup_callback(raw_text)
            except Exception:
                term = None
        if term:
            self.message.configure(text=f"{term.get('chinese','')}  {term.get('english','')}\n{term.get('description','')}")
            self.on_status(f"悬停匹配成功：{term.get('english','')} → {term.get('chinese','')}")
        else:
            self.message.configure(text=f"已读取：{raw_text}\n专业词库暂无匹配；可继续完善词条")
            self.on_status(f"已读取控件文字「{raw_text[:70]}」，但未匹配到词条。")
        try:
            self.window.deiconify()
            self.window.attributes("-topmost", True)
            self.window.lift()
        except tk.TclError:
            pass

    def start(self):
        if os.name != "nt":
            self.on_status("实时悬停目前仅支持 Windows。")
            return
        if self.enabled:
            return
        self.enabled = True
        self.last_target = None
        self.last_point = None
        self.on_status("实时悬停已开启：请将鼠标移到 Notch 控件上。")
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
        self.last_point = None
        self.on_status("实时悬停已关闭。")

    def toggle(self):
        self.stop() if self.enabled else self.start()

    def _drain_results(self, x, y):
        latest = None
        try:
            while True:
                item = self.result_queue.get_nowait()
                if abs(item[0] - x) <= 24 and abs(item[1] - y) <= 24:
                    latest = item[2]
        except queue.Empty:
            pass
        if latest is not None:
            self._show_text(latest.get("text", ""))
            if latest.get("text"):
                self.on_status("已读取鼠标下方控件的可访问文本；正在匹配词库。")
            elif latest.get("detail"):
                self.on_status(f"已定位 Notch；UI Automation 暂未读到文字（{latest['detail']}），OCR 后备识别待接入。")

    def _poll(self):
        self.after_id = None
        if not self.enabled:
            return
        try:
            result = self._window_under_cursor()
            if result and result[0] in self.NOTCH_PROCESS_NAMES:
                _exe, x, y = result
                self.window.geometry(f"+{x + 20}+{y + 22}")
                if not self.window.winfo_viewable():
                    self.window.deiconify()
                if self.last_target != "notch":
                    self.current_text = ""
                    self.message.configure(text="已定位 Notch\n正在读取鼠标指向的控件……")
                    self.on_status("已识别 NotchIndie.exe；正在尝试读取鼠标指向的控件文字。")
                    self.last_target = "notch"
                point = (x, y)
                moved = (self.last_point is None or
                         abs(point[0] - self.last_point[0]) >= 8 or
                         abs(point[1] - self.last_point[1]) >= 8)
                if moved and __import__("time").monotonic() - self.last_uia_at >= 0.12:
                    self.last_point = point
                    self._request_uia(x, y)
                self._drain_results(x, y)
            else:
                if self.window.winfo_viewable():
                    self.window.withdraw()
                if self.last_target != "outside":
                    self.on_status("实时悬停已开启：鼠标移入 Notch 窗口后显示。")
                self.last_target = "outside"
                self.last_point = None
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
