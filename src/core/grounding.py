# src/core/grounding.py
from typing import Dict, Any, Optional
import re


class CommandGrounding:
    """Maps natural language commands to structured intents"""
    
    INTENT_PATTERNS = {
        'open': {
            'keywords': ['open', 'launch', 'start', 'run'],
            'type': 'create',
            'tool_hint': 'browser'
        },
        'click': {
            'keywords': ['click', 'press', 'tap', 'select', 'choose'],
            'type': 'modify',
            'tool_hint': 'browser'
        },
        'search': {
            'keywords': ['search', 'find', 'look for', 'query'],
            'type': 'research',
            'tool_hint': 'browser'
        },
        'type': {
            'keywords': ['type', 'enter', 'input', 'write', 'fill'],
            'type': 'modify',
            'tool_hint': 'browser'
        },
        'play': {
            'keywords': ['play', 'watch', 'view', 'show'],
            'type': 'modify',
            'tool_hint': 'browser'
        },
        'read': {
            'keywords': ['read', 'get', 'extract', 'capture'],
            'type': 'research',
            'tool_hint': 'vision'
        },
        'wait': {
            'keywords': ['wait', 'pause', 'delay'],
            'type': 'analyze',
            'tool_hint': 'system'
        }
    }
    
    @staticmethod
    def find_element_coordinates(target: str, vision_context: Optional[Dict[str, Any]]) -> Optional[tuple]:
        """Find element coordinates from vision context"""
        if not vision_context or 'elements' not in vision_context:
            return None
        
        target_lower = target.lower()
        for elem in vision_context['elements']:
            elem_text = elem.get('text', '').lower()
            if target_lower in elem_text or elem_text in target_lower:
                location = elem.get('location', [])
                if len(location) >= 4:
                    x, y, w, h = location[0], location[1], location[2], location[3]
                    # Return center of element
                    return (x + w // 2, y + h // 2)
        
        return None
    
    @staticmethod
    def ground_command(command: str, vision_context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Ground natural language command into structured intent
        
        Returns:
            {
                "intent": "open|click|search|type|play|read|wait",
                "action": "refined action description",
                "type": "research|create|modify|analyze",
                "tool_hint": "browser|vision|system",
                "target": "extracted target if found",
                "confidence": float
            }
        """
        command_lower = command.lower()
        
        # Find matching intent
        best_match = None
        best_score = 0.0
        
        for intent, pattern in CommandGrounding.INTENT_PATTERNS.items():
            for keyword in pattern['keywords']:
                if keyword in command_lower:
                    score = len(keyword) / len(command_lower)
                    if score > best_score:
                        best_score = score
                        best_match = (intent, pattern)
                        break
        
        if not best_match:
            return {
                "intent": "unknown",
                "action": command,
                "type": "analyze",
                "tool_hint": None,
                "target": None,
                "confidence": 0.0
            }
        
        intent, pattern = best_match
        
        # Extract target from command
        target = CommandGrounding._extract_target(command, intent, vision_context)
        
        # Refine action description
        action = CommandGrounding._refine_action(command, intent, target)
        
        return {
            "intent": intent,
            "action": action,
            "type": pattern['type'],
            "tool_hint": pattern['tool_hint'],
            "target": target,
            "confidence": min(1.0, best_score * 2.0)
        }
    
    @staticmethod
    def _extract_target(command: str, intent: str, vision_context: Optional[Dict[str, Any]]) -> Optional[str]:
        """Extract target from command using vision context if available"""
        command_lower = command.lower()
        
        # Try to extract quoted strings
        quoted = re.findall(r'"([^"]*)"', command)
        if quoted:
            return quoted[0]
        
        quoted = re.findall(r"'([^']*)'", command)
        if quoted:
            return quoted[0]
        
        # For click/search, try to find target after keyword
        if intent in ['click', 'search', 'type', 'play']:
            for keyword in CommandGrounding.INTENT_PATTERNS[intent]['keywords']:
                if keyword in command_lower:
                    parts = command_lower.split(keyword, 1)
                    if len(parts) > 1:
                        target = parts[1].strip()
                        # Remove common prepositions
                        for prep in ['for', 'on', 'the', 'a', 'an', 'to']:
                            if target.startswith(prep + ' '):
                                target = target[len(prep) + 1:]
                        if target and len(target) > 2:
                            return target
        
        # Try to match with vision elements
        if vision_context and 'elements' in vision_context:
            for elem in vision_context['elements']:
                elem_text = elem.get('text', '').lower()
                if elem_text and elem_text in command_lower:
                    return elem.get('text')
        
        return None
    
    @staticmethod
    def _refine_action(command: str, intent: str, target: Optional[str]) -> str:
        """Refine action description for planner"""
        if target:
            if intent == 'click':
                # Try to find coordinates from vision
                coords = CommandGrounding.find_element_coordinates(target, None)
                if coords:
                    return f"Click at {coords[0]},{coords[1]}"
                return f"Click on '{target}'"
            elif intent == 'search':
                return f"Search for '{target}'"
            elif intent == 'type':
                return f"Type '{target}' into input field"
            elif intent == 'play':
                return f"Play '{target}'"
            elif intent == 'open':
                return f"Open '{target}'"
        
        return command

