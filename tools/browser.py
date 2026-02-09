# src/tools/browser.py
import webbrowser
import urllib.parse
from typing import Dict, Any
from .base import Tool, ToolResult, ToolStatus


class BrowserTool(Tool):
    SEARCH_ENGINES = {
        'google': 'https://www.google.com/search?q=',
        'duckduckgo': 'https://duckduckgo.com/?q=',
        'bing': 'https://www.bing.com/search?q='
    }
    
    def __init__(self, default_engine: str = 'google'):
        super().__init__("browser")
        self.default_engine = default_engine
    
    def can_handle(self, step: Dict[str, Any]) -> bool:
        action = step.get('action', '').lower()
        keywords = [
            'browse', 'browser', 'open', 'search', 'web',
            'website', 'url', 'google', 'look up', 'find online'
        ]
        return any(keyword in action for keyword in keywords)
    
    def _open_url(self, url: str) -> ToolResult:
        try:
            if not url.startswith(('http://', 'https://')):
                url = 'https://' + url
            
            webbrowser.open(url)
            
            return self._success(
                f"Opened URL in browser: {url}",
                data={"url": url}
            )
        except Exception as e:
            return self._failure(
                f"Failed to open URL: {str(e)}",
                "BROWSER_ERROR"
            )
    
    def _search(self, query: str, engine: str = None) -> ToolResult:
        try:
            engine = engine or self.default_engine
            
            if engine not in self.SEARCH_ENGINES:
                return self._failure(
                    f"Unknown search engine: {engine}",
                    "INVALID_ENGINE"
                )
            
            encoded_query = urllib.parse.quote_plus(query)
            search_url = self.SEARCH_ENGINES[engine] + encoded_query
            
            webbrowser.open(search_url)
            
            return self._success(
                f"Opened search for '{query}' using {engine}",
                data={"query": query, "engine": engine, "url": search_url}
            )
        except Exception as e:
            return self._failure(
                f"Failed to perform search: {str(e)}",
                "SEARCH_ERROR"
            )
    
    def execute(self, step: Dict[str, Any]) -> ToolResult:
        if not self.can_handle(step):
            return self._not_applicable()
        
        action = step.get('action', '').lower()
        
        # Check if it's a search operation
        if 'search' in action or 'look up' in action or 'find' in action:
            # Extract search query
            for keyword in ['search', 'look up', 'find']:
                if keyword in action:
                    parts = action.split(keyword, 1)
                    if len(parts) > 1:
                        query = parts[1].strip().strip('"\' ')
                        for prep in ['for', 'about', 'on']:
                            if query.startswith(prep + ' '):
                                query = query[len(prep) + 1:]
                        
                        if query:
                            return self._search(query)
            
            return self._failure(
                "Could not determine search query from action",
                "PARSE_ERROR"
            )
        
        # Check if it's a direct URL open
        elif 'open' in action or 'browse' in action or 'visit' in action:
            words = action.split()
            for word in words:
                if '.' in word and not word.endswith('.'):
                    # Likely a URL
                    url = word.strip('"\' ')
                    return self._open_url(url)
            
            return self._failure(
                "Could not determine URL from action",
                "PARSE_ERROR"
            )
        
        else:
            return self._failure(
                f"Unsupported browser operation: {action}",
                "UNSUPPORTED_OPERATION"
            )