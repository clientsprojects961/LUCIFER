import pyautogui
import time
import webbrowser
import urllib.parse
from typing import Dict, Any
from .base import Tool, ToolResult, ToolStatus
import re


class BrowserTool(Tool):
    def __init__(self):
        super().__init__("browser")
        self.capabilities = [
            "open_url",
            "open_browser",
            "search_google",
            "search_youtube",
            "click_first_result",
            "play_video",
            "scroll"
        ]
        self.forbidden_actions = []
        self.trigger_patterns = [
            r'\bopen\s+(url|website|browser|youtube|google|chrome)',
            r'\bsearch\s+(google|youtube|web)',
            r'\bgo\s+to\s+',
            r'\bvisit\s+',
            r'\bbrowse\s+to\s+',
            r'\bclick\s+(first|result|video)',
            r'\bplay\s+video',
            r'\bplay\s+first',
            r'\bscroll\s+',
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
        
        if 'open' in action and ('browser' in action or 'chrome' in action):
            return self._open_browser()
        elif 'open' in action or 'go to' in action or 'visit' in action or 'browse' in action:
            return self._open_url(action)
        elif 'search' in action:
            return self._search(action)
        elif 'click' in action and ('first' in action or 'result' in action or 'video' in action):
            return self._click_first_result()
        elif 'play' in action and ('video' in action or 'first' in action):
            return self._play_video()
        elif 'scroll' in action:
            return self._scroll(action)
        else:
            return self._failure(f"Unsupported browser action: {action}", "UNSUPPORTED_ACTION")
    
    def _open_browser(self) -> ToolResult:
        try:
            webbrowser.open('https://www.google.com')
            time.sleep(2)
            return self._success("Opened browser", {"url": "https://www.google.com"})
        except Exception as e:
            return self._failure(f"Failed to open browser: {str(e)}", "OPEN_BROWSER_ERROR")
    
    def _open_url(self, action: str) -> ToolResult:
        try:
            url = None
            
            if 'youtube' in action.lower():
                url = 'https://www.youtube.com'
            elif 'google' in action.lower():
                url = 'https://www.google.com'
            elif 'chrome' in action.lower() or 'browser' in action.lower():
                url = 'https://www.google.com'
            else:
                url_match = re.search(r"(https?://[^\s]+|www\.[^\s]+|[a-z]+\.[a-z]+)", action, re.IGNORECASE)
                if url_match:
                    url = url_match.group(1)
                    if not url.startswith('http'):
                        url = 'https://' + url
            
            if not url:
                return self._failure("Could not extract URL from action", "PARSE_ERROR")
            
            webbrowser.open(url)
            time.sleep(2)
            return self._success(f"Opened URL: {url}", {"url": url})
        except Exception as e:
            return self._failure(f"Failed to open URL: {str(e)}", "OPEN_URL_ERROR")
    
    def _search(self, action: str) -> ToolResult:
        try:
            query = None
            engine = 'google'
            
            if 'youtube' in action:
                engine = 'youtube'
            
            query_match = re.search(r"search\s+(?:google|youtube|web)?\s+(?:for\s+)?['\"]?([^'\"]+)['\"]?", action)
            if not query_match:
                parts = action.split('search', 1)
                if len(parts) > 1:
                    query = parts[1].strip().strip('"\'')
                    for prep in ['for', 'about', 'on', 'google', 'youtube', 'web']:
                        if query.startswith(prep + ' '):
                            query = query[len(prep) + 1:].strip()
            
            if query_match:
                query = query_match.group(1)
            
            if not query:
                return self._failure("Could not extract search query", "PARSE_ERROR")
            
            if engine == 'youtube':
                url = f"https://www.youtube.com/results?search_query={urllib.parse.quote_plus(query)}"
            else:
                url = f"https://www.google.com/search?q={urllib.parse.quote_plus(query)}"
            
            webbrowser.open(url)
            time.sleep(3)
            return self._success(f"Searched for: {query}", {"query": query, "url": url, "engine": engine})
        except Exception as e:
            return self._failure(f"Search failed: {str(e)}", "SEARCH_ERROR")
    
    def _click_first_result(self) -> ToolResult:
        try:
            time.sleep(2)
            screen_width, screen_height = pyautogui.size()
            
            search_y = screen_height // 3
            pyautogui.click(screen_width // 2, search_y)
            time.sleep(1)
            
            return self._success("Clicked first result", {"method": "screen_click"})
        except Exception as e:
            return self._failure(f"Click first result failed: {str(e)}", "CLICK_ERROR")
    
    def _play_video(self) -> ToolResult:
        try:
            time.sleep(2)
            screen_width, screen_height = pyautogui.size()
            center_x, center_y = screen_width // 2, screen_height // 2
            
            pyautogui.click(center_x, center_y)
            time.sleep(1)
            
            pyautogui.press('space')
            time.sleep(0.5)
            
            return self._success("Started playing video")
        except Exception as e:
            return self._failure(f"Play video failed: {str(e)}", "PLAY_ERROR")
    
    def _scroll(self, action: str) -> ToolResult:
        try:
            direction = 'down'
            if 'up' in action:
                direction = 'up'
            
            scroll_amount = 3
            if direction == 'down':
                pyautogui.scroll(-scroll_amount)
            else:
                pyautogui.scroll(scroll_amount)
            
            time.sleep(0.5)
            return self._success(f"Scrolled {direction}", {"direction": direction})
        except Exception as e:
            return self._failure(f"Scroll failed: {str(e)}", "SCROLL_ERROR")
