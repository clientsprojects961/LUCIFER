import pyautogui
import time
from typing import Dict, Any, List
from .base import Tool, ToolResult, ToolStatus
import re


class DesktopTool(Tool):
    def __init__(self):
        super().__init__("desktop")
        self.capabilities = [
            "move_mouse",
            "click",
            "type_text",
            "press_hotkeys",
            "open_apps",
            "screenshot"
        ]
        self.forbidden_actions = [
            "delete system files",
            "format disk",
            "shutdown",
            "restart"
        ]
        self.trigger_patterns = [
            r'\bclick\b',
            r'\btype\b',
            r'\bpress\b',
            r'\bopen\s+(app|application|program|chrome)',
            r'\bmove\s+mouse\b',
            r'\bscreenshot\b',
            r'\btake\s+screen\b',
            r'\bhotkey\b',
            r'\bkeyboard\b',
            r'\bopen\s+chrome\b',
        ]
        pyautogui.FAILSAFE = True
        pyautogui.PAUSE = 0.1
    
    def can_handle(self, step: Dict[str, Any]) -> bool:
        action = step.get('action', '').lower()
        for pattern in self.trigger_patterns:
            if isinstance(pattern, str):
                if pattern in action:
                    return True
            elif isinstance(pattern, re.Pattern):
                if pattern.search(action):
                    return True
        return False
    
    def execute(self, step: Dict[str, Any]) -> ToolResult:
        action = step.get('action', '').lower()
        
        if 'click' in action:
            return self._click(action)
        elif 'type' in action or 'enter' in action or 'input' in action:
            return self._type_text(action)
        elif 'press' in action or 'hotkey' in action:
            return self._press_hotkey(action)
        elif 'open' in action and ('app' in action or 'application' in action or 'program' in action or 'chrome' in action):
            return self._open_app(action)
        elif 'move' in action and 'mouse' in action:
            return self._move_mouse(action)
        elif 'screenshot' in action or 'screen' in action:
            return self._screenshot()
        else:
            return self._failure(f"Unsupported desktop action: {action}", "UNSUPPORTED_ACTION")
    
    def _click(self, action: str) -> ToolResult:
        try:
            coords = self._extract_coordinates(action)
            if coords:
                x, y = coords
                pyautogui.click(x, y)
                return self._success(f"Clicked at ({x}, {y})", {"x": x, "y": y})
            
            text_match = re.search(r"click\s+(?:on\s+)?['\"]([^'\"]+)['\"]", action)
            if text_match:
                target = text_match.group(1)
                return self._failure(f"Cannot click on text '{target}' without coordinates. Use ScreenTool to find element first.", "COORDINATES_REQUIRED")
            
            screen_width, screen_height = pyautogui.size()
            center_x, center_y = screen_width // 2, screen_height // 2
            pyautogui.click(center_x, center_y)
            return self._success(f"Clicked at screen center ({center_x}, {center_y})", {"x": center_x, "y": center_y})
        except Exception as e:
            return self._failure(f"Click failed: {str(e)}", "CLICK_ERROR")
    
    def _type_text(self, action: str) -> ToolResult:
        try:
            text_match = re.search(r"type\s+(?:text\s+)?['\"]([^'\"]+)['\"]", action)
            if not text_match:
                text_match = re.search(r"type\s+(?:text\s+)?(\w+)", action)
            
            if text_match:
                text = text_match.group(1)
                pyautogui.write(text, interval=0.05)
                return self._success(f"Typed: {text}", {"text": text})
            
            return self._failure("Could not extract text to type", "PARSE_ERROR")
        except Exception as e:
            return self._failure(f"Type failed: {str(e)}", "TYPE_ERROR")
    
    def _press_hotkey(self, action: str) -> ToolResult:
        try:
            key_match = re.search(r"press\s+(?:key\s+)?['\"]?([^'\"]+)['\"]?", action)
            if not key_match:
                key_match = re.search(r"hotkey\s+['\"]?([^'\"]+)['\"]?", action)
            
            if key_match:
                keys = key_match.group(1).split('+')
                keys = [k.strip().lower() for k in keys]
                pyautogui.hotkey(*keys)
                return self._success(f"Pressed hotkey: {'+'.join(keys)}", {"keys": keys})
            
            return self._failure("Could not extract hotkey", "PARSE_ERROR")
        except Exception as e:
            return self._failure(f"Hotkey failed: {str(e)}", "HOTKEY_ERROR")
    
    def _open_app(self, action: str) -> ToolResult:
        try:
            app_match = re.search(r"open\s+(?:app|application|program)\s+['\"]?([^'\"]+)['\"]?", action, re.IGNORECASE)
            if not app_match:
                app_match = re.search(r"open\s+['\"]?([^'\"]+)['\"]?", action, re.IGNORECASE)
            
            if app_match:
                app_name = app_match.group(1).lower()
                
                if 'chrome' in app_name or 'browser' in app_name:
                    import webbrowser
                    webbrowser.open('https://www.google.com')
                    time.sleep(1)
                    return self._success(f"Opened browser", {"app": "browser"})
                
                pyautogui.hotkey('win')
                time.sleep(0.5)
                pyautogui.write(app_name, interval=0.1)
                time.sleep(0.5)
                pyautogui.press('enter')
                time.sleep(1)
                return self._success(f"Opened application: {app_name}", {"app": app_name})
            
            return self._failure("Could not extract application name", "PARSE_ERROR")
        except Exception as e:
            return self._failure(f"Open app failed: {str(e)}", "OPEN_APP_ERROR")
    
    def _move_mouse(self, action: str) -> ToolResult:
        try:
            coords = self._extract_coordinates(action)
            if coords:
                x, y = coords
                pyautogui.moveTo(x, y, duration=0.5)
                return self._success(f"Moved mouse to ({x}, {y})", {"x": x, "y": y})
            
            return self._failure("Could not extract coordinates", "PARSE_ERROR")
        except Exception as e:
            return self._failure(f"Move mouse failed: {str(e)}", "MOVE_ERROR")
    
    def _screenshot(self) -> ToolResult:
        try:
            screenshot = pyautogui.screenshot()
            timestamp = int(time.time())
            filename = f"screenshot_{timestamp}.png"
            screenshot.save(filename)
            return self._success(f"Screenshot saved: {filename}", {"filename": filename})
        except Exception as e:
            return self._failure(f"Screenshot failed: {str(e)}", "SCREENSHOT_ERROR")
    
    def _extract_coordinates(self, action: str) -> tuple[int, int] | None:
        coord_pattern = r'\(?\s*(\d+)\s*,\s*(\d+)\s*\)?'
        match = re.search(coord_pattern, action)
        if match:
            return (int(match.group(1)), int(match.group(2)))
        return None

