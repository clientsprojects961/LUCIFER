# src/tools/vision.py
from typing import Dict, Any
from .base import Tool, ToolResult, ToolStatus
from src.interfaces.vision import VisionInterface, ElementType


class VisionTool(Tool):
    def __init__(self, vision_interface: VisionInterface):
        super().__init__("vision")
        self.vision = vision_interface
    
    def can_handle(self, step: Dict[str, Any]) -> bool:
        action = step.get('action', '').lower()
        keywords = [
            'screenshot', 'screen', 'capture', 'see', 'look', 'view',
            'visual', 'display', 'visible', 'ocr', 'read screen',
            'what is on', 'show me'
        ]
        return any(keyword in action for keyword in keywords)
    
    def _analyze_screen(self, annotate: bool = False) -> ToolResult:
        try:
            snapshot = self.vision.analyze_screen(save_screenshot=True)
            
            # Optionally create annotated version
            annotated_path = None
            if annotate:
                annotated_path = self.vision.draw_bounding_boxes(snapshot)
            
            return self._success(
                f"Screen analyzed: {snapshot.screen_summary}",
                data={
                    "snapshot": snapshot.to_dict(),
                    "screenshot_path": snapshot.screenshot_path,
                    "annotated_path": annotated_path
                }
            )
        
        except Exception as e:
            return self._failure(
                f"Failed to analyze screen: {str(e)}",
                "VISION_ERROR"
            )
    
    def _search_screen_element(self, query: str) -> ToolResult:
        try:
            snapshot = self.vision.analyze_screen(save_screenshot=True)
            
            # Search for matching elements
            results = self.vision.search_elements_by_text(snapshot, query, case_sensitive=False)
            
            if not results:
                return self._success(
                    f"No elements found matching '{query}' on screen",
                    data={
                        "query": query,
                        "found": False,
                        "matches": []
                    }
                )
            
            matches_data = [elem.to_dict() for elem in results]
            
            return self._success(
                f"Found {len(results)} element(s) matching '{query}'",
                data={
                    "query": query,
                    "found": True,
                    "matches": matches_data,
                    "screen_summary": snapshot.screen_summary
                }
            )
        
        except Exception as e:
            return self._failure(
                f"Failed to search screen: {str(e)}",
                "SEARCH_ERROR"
            )
    
    def _find_element_type(self, element_type_str: str) -> ToolResult:
        try:
            # Parse element type
            try:
                element_type = ElementType(element_type_str.lower())
            except ValueError:
                return self._failure(
                    f"Invalid element type: {element_type_str}. Valid types: {[e.value for e in ElementType]}",
                    "INVALID_TYPE"
                )
            
            snapshot = self.vision.analyze_screen(save_screenshot=True)
            
            # Filter by type
            results = self.vision.filter_elements_by_type(snapshot, element_type)
            
            if not results:
                return self._success(
                    f"No {element_type.value} elements found on screen",
                    data={
                        "element_type": element_type.value,
                        "found": False,
                        "matches": []
                    }
                )
            
            matches_data = [elem.to_dict() for elem in results]
            
            return self._success(
                f"Found {len(results)} {element_type.value} element(s)",
                data={
                    "element_type": element_type.value,
                    "found": True,
                    "matches": matches_data,
                    "screen_summary": snapshot.screen_summary
                }
            )
        
        except Exception as e:
            return self._failure(
                f"Failed to find elements: {str(e)}",
                "FIND_ERROR"
            )
    
    def execute(self, step: Dict[str, Any]) -> ToolResult:
        if not self.can_handle(step):
            return self._not_applicable()
        
        action = step.get('action', '').lower()
        
        # Determine operation type
        if 'search' in action or 'find' in action or 'look for' in action:
            # Extract search query
            for keyword in ['search', 'find', 'look for']:
                if keyword in action:
                    parts = action.split(keyword, 1)
                    if len(parts) > 1:
                        query = parts[1].strip().strip('"\' ')
                        # Remove common prepositions
                        for prep in ['for', 'on screen', 'on the screen']:
                            if query.startswith(prep + ' '):
                                query = query[len(prep) + 1:]
                        
                        if query:
                            # Check if searching for element type
                            if query in [e.value for e in ElementType]:
                                return self._find_element_type(query)
                            else:
                                return self._search_screen_element(query)
            
            return self._failure(
                "Could not determine search query from action",
                "PARSE_ERROR"
            )
        
        elif 'screenshot' in action or 'capture' in action or 'analyze' in action:
            # Check if annotation is requested
            annotate = 'annotate' in action or 'draw' in action or 'boxes' in action
            return self._analyze_screen(annotate=annotate)
        
        elif 'see' in action or 'view' in action or 'look' in action or 'what' in action:
            # General screen analysis
            return self._analyze_screen(annotate=False)
        
        else:
            return self._failure(
                f"Unsupported vision operation: {action}",
                "UNSUPPORTED_OPERATION"
            )