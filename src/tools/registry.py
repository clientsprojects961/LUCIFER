import re
from typing import List, Dict, Any, Optional
from .base import Tool


class ToolRegistry:
    def __init__(self):
        self.tools: List[Tool] = []
        self._forbidden_patterns = [
            r'delete.*system',
            r'rm.*-rf.*/',
            r'shutdown',
            r'restart',
            r'format.*disk',
            r'admin.*privilege',
            r'sudo',
            r'rm.*-rf.*\$',
        ]
    
    def register(self, tool: Tool):
        if not isinstance(tool, Tool):
            raise TypeError(f"Tool must be instance of Tool, got {type(tool)}")
        if tool.name in [t.name for t in self.tools]:
            raise ValueError(f"Tool with name '{tool.name}' already registered")
        self.tools.append(tool)
    
    def find_tool(self, step: Dict[str, Any]) -> Optional[Tool]:
        action = step.get('action', '').lower()
        matches = []
        
        for tool in self.tools:
            if hasattr(tool, 'trigger_patterns'):
                for pattern in tool.trigger_patterns:
                    if isinstance(pattern, str):
                        if pattern.lower() in action:
                            matches.append(tool)
                            break
                    elif isinstance(pattern, re.Pattern):
                        if pattern.search(action):
                            matches.append(tool)
                            break
        
        if len(matches) == 0:
            return None
        if len(matches) > 1:
            tool_names = [t.name for t in matches]
            raise RuntimeError(f"Multiple tools matched: {tool_names}. Step: {step.get('action')}")
        
        return matches[0]
    
    def check_safety(self, step: Dict[str, Any]) -> tuple[bool, Optional[str]]:
        action = step.get('action', '').lower()
        
        for pattern in self._forbidden_patterns:
            if re.search(pattern, action, re.IGNORECASE):
                return False, f"Forbidden action detected: {pattern}"
        
        if hasattr(step, 'forbidden_actions'):
            for forbidden in step.get('forbidden_actions', []):
                if forbidden.lower() in action:
                    return False, f"Forbidden action: {forbidden}"
        
        return True, None
    
    def get_all_tools(self) -> List[Tool]:
        return self.tools.copy()

