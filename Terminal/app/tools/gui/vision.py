"""
Screen Geometry, Monitor Metrics, and Foreground Window Analysis Tool
"""

import ctypes
from ctypes import wintypes
from typing import Any, Dict
from app.models.tools import PermissionLevel
from app.tools.base import BaseTool

user32 = ctypes.windll.user32

SM_CXSCREEN = 0
SM_CYSCREEN = 1
SM_CXVIRTUALSCREEN = 78
SM_CYVIRTUALSCREEN = 79


class RECT(ctypes.Structure):
    _fields_ = [
        ("left", wintypes.LONG),
        ("top", wintypes.LONG),
        ("right", wintypes.LONG),
        ("bottom", wintypes.LONG),
    ]


class POINT(ctypes.Structure):
    _fields_ = [
        ("x", wintypes.LONG),
        ("y", wintypes.LONG),
    ]


class AnalyzeScreenStateTool(BaseTool):
    """Tool to inspect screen resolution, cursor position, and foreground window boundaries."""

    name = "gui_analyze_screen"
    description = (
        "Inspect screen resolution, multi-monitor bounds, current cursor coordinate, and "
        "active foreground window position and size."
    )
    category = "gui"
    permission_level = PermissionLevel.LEVEL_0_READ_ONLY

    def get_parameters_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        }

    def _run(self) -> Dict[str, Any]:
        # 1. Screen dimensions
        screen_w = user32.GetSystemMetrics(SM_CXSCREEN)
        screen_h = user32.GetSystemMetrics(SM_CYSCREEN)
        virt_w = user32.GetSystemMetrics(SM_CXVIRTUALSCREEN) or screen_w
        virt_h = user32.GetSystemMetrics(SM_CYVIRTUALSCREEN) or screen_h

        # 2. Cursor Position
        pt = POINT()
        user32.GetCursorPos(ctypes.byref(pt))

        # 3. Foreground Window
        fg_hwnd = user32.GetForegroundWindow()
        fg_title = ""
        fg_rect_dict = {}

        if fg_hwnd:
            length = user32.GetWindowTextLengthW(fg_hwnd)
            if length > 0:
                buf = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(fg_hwnd, buf, length + 1)
                fg_title = buf.value

            rect = RECT()
            if user32.GetWindowRect(fg_hwnd, ctypes.byref(rect)):
                fg_rect_dict = {
                    "left": rect.left,
                    "top": rect.top,
                    "right": rect.right,
                    "bottom": rect.bottom,
                    "width": rect.right - rect.left,
                    "height": rect.bottom - rect.top,
                }

        return {
            "primary_screen": {
                "width": screen_w,
                "height": screen_h,
            },
            "virtual_desktop": {
                "width": virt_w,
                "height": virt_h,
            },
            "cursor_position": {
                "x": pt.x,
                "y": pt.y,
            },
            "foreground_window": {
                "hwnd": int(fg_hwnd),
                "title": fg_title,
                "bounds": fg_rect_dict,
            },
        }
