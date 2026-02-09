import pyautogui
from typing import Dict, Any, List
from .base import Tool, ToolResult, ToolStatus
import re

try:
    import pytesseract
    from PIL import Image
    OCR_AVAILABLE = True
except ImportError:
    OCR_AVAILABLE = False

VISION_AVAILABLE = True


class ScreenTool(Tool):
    def __init__(self, vision_interface=None):
        super().__init__("screen")
        self.capabilities = [
            "screenshot",
            "ocr_text",
            "screen_description"
        ]
        self.forbidden_actions = []
        self.trigger_patterns = [
            r'\bscreenshot\b',
            r'\bscreen\s+shot\b',
            r'\btake\s+screen\b',
            r'\bocr\b',
            r'\bdescribe\s+screen\b',
            r'\bwhat\s+on\s+screen\b',
            r'\bsee\s+screen\b',
        ]
        self.vision_interface = vision_interface
    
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
        
        if 'screenshot' in action or 'screen shot' in action or 'take screen' in action:
            return self._screenshot()
        elif 'ocr' in action or 'text' in action:
            return self._ocr_text()
        elif 'describe' in action or 'what' in action or 'see' in action:
            return self._screen_description()
        else:
            return self._screenshot()
    
    def _screenshot(self) -> ToolResult:
        try:
            screenshot = pyautogui.screenshot()
            import time
            timestamp = int(time.time())
            filename = f"screenshot_{timestamp}.png"
            screenshot.save(filename)
            return self._success(f"Screenshot saved: {filename}", {"filename": filename, "image": screenshot})
        except Exception as e:
            return self._failure(f"Screenshot failed: {str(e)}", "SCREENSHOT_ERROR")
    
    def _ocr_text(self) -> ToolResult:
        if not OCR_AVAILABLE:
            return self._failure("OCR not available. Install pytesseract", "OCR_MISSING")
        
        try:
            screenshot = pyautogui.screenshot()
            text = pytesseract.image_to_string(screenshot)
            return self._success("OCR completed", {"text": text, "lines": text.split('\n')})
        except Exception as e:
            return self._failure(f"OCR failed: {str(e)}", "OCR_ERROR")
    
    def _screen_description(self) -> ToolResult:
        from src.core.voice import say
        if self.vision_interface and VISION_AVAILABLE:
            try:
                snapshot = self.vision_interface.analyze_screen()
                summary = snapshot.summary
                elements = [elem.to_dict() for elem in snapshot.elements[:10]]
                say(f"Screen shows: {summary[:200]}")
                return self._success("Screen description generated", {
                    "summary": summary,
                    "elements": elements,
                    "element_count": len(snapshot.elements)
                })
            except Exception as e:
                say(f"Screen analysis failed: {str(e)}")
                return self._failure(f"Screen description failed: {str(e)}", "DESCRIPTION_ERROR")
        else:
            result = self._ocr_text()
            if result.status == ToolStatus.SUCCESS and result.data:
                text = result.data.get('text', '')[:200]
                say(f"Screen text: {text}")
            return result

