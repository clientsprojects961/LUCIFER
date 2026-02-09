# src/interfaces/vision.py
import json
import base64
from io import BytesIO
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime

try:
    import pyautogui
    import pytesseract
    from PIL import Image, ImageDraw
    import cv2
    import numpy as np
    VISION_AVAILABLE = True
except ImportError:
    VISION_AVAILABLE = False


class ElementType(Enum):
    BUTTON = "button"
    LINK = "link"
    INPUT = "input"
    TEXT = "text"
    IMAGE = "image"
    MENU = "menu"
    ICON = "icon"
    UNKNOWN = "unknown"


@dataclass
class UIElement:
    text: str
    element_type: ElementType
    location: Tuple[int, int, int, int]  # (x, y, width, height)
    confidence: float = 0.0
    
    def to_dict(self) -> Dict[str, Any]:
        """Return element in planner-consumable format"""
        return {
            "text": self.text,
            "type": self.element_type.value,
            "location": list(self.location)  # [x, y, width, height]
        }


@dataclass
class VisionSnapshot:
    timestamp: datetime
    screen_summary: str
    elements: List[UIElement] = field(default_factory=list)
    screenshot_path: Optional[str] = None
    resolution: Optional[Tuple[int, int]] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Return structured JSON format for planner consumption"""
        return {
            "screen_summary": self.screen_summary,
            "elements": [elem.to_dict() for elem in self.elements]
        }
    
    def to_full_dict(self) -> Dict[str, Any]:
        """Return full snapshot with metadata"""
        return {
            "timestamp": self.timestamp.isoformat(),
            "screen_summary": self.screen_summary,
            "elements": [elem.to_dict() for elem in self.elements],
            "screenshot_path": self.screenshot_path,
            "resolution": list(self.resolution) if self.resolution else None,
            "element_count": len(self.elements)
        }
    
    def to_json(self) -> str:
        """Return JSON in planner-consumable format"""
        return json.dumps(self.to_dict(), indent=2)


class VisionInterface:
    def __init__(self, workspace_path: str = "./workspace/vision"):
        if not VISION_AVAILABLE:
            raise RuntimeError(
                "Vision dependencies not installed. Install with: "
                "pip install pyautogui pytesseract pillow opencv-python"
            )
        
        self.workspace_path = Path(workspace_path)
        self.workspace_path.mkdir(parents=True, exist_ok=True)
        
        # Try to set tesseract path for common installations
        self._configure_tesseract()
    
    def _configure_tesseract(self):
        """Try to find tesseract executable"""
        possible_paths = [
            r"C:\Program Files\Tesseract-OCR\tesseract.exe",
            r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
            "/usr/bin/tesseract",
            "/usr/local/bin/tesseract",
            "/opt/homebrew/bin/tesseract"
        ]
        
        for path in possible_paths:
            if Path(path).exists():
                pytesseract.pytesseract.tesseract_cmd = path
                return
    
    def capture_screenshot(self, save: bool = True) -> Tuple[Image.Image, Optional[str]]:
        """
        Capture current screen
        
        Returns:
            Tuple of (PIL Image, path if saved)
        """
        try:
            screenshot = pyautogui.screenshot()
            
            screenshot_path = None
            if save:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                screenshot_path = str(self.workspace_path / f"screenshot_{timestamp}.png")
                screenshot.save(screenshot_path)
            
            return screenshot, screenshot_path
        
        except Exception as e:
            raise RuntimeError(f"Failed to capture screenshot: {str(e)}")
    
    def extract_text_ocr(self, image: Image.Image) -> List[Dict[str, Any]]:
        """
        Extract text and bounding boxes using OCR
        
        Returns:
            List of dicts with 'text', 'conf', 'left', 'top', 'width', 'height'
        """
        try:
            # Get detailed OCR data
            ocr_data = pytesseract.image_to_data(image, output_type=pytesseract.Output.DICT)
            
            # Filter and structure results
            results = []
            n_boxes = len(ocr_data['text'])
            
            for i in range(n_boxes):
                text = ocr_data['text'][i].strip()
                conf = float(ocr_data['conf'][i])
                
                # Filter out empty text and low confidence
                if text and conf > 30:
                    results.append({
                        'text': text,
                        'conf': conf,
                        'left': ocr_data['left'][i],
                        'top': ocr_data['top'][i],
                        'width': ocr_data['width'][i],
                        'height': ocr_data['height'][i]
                    })
            
            return results
        
        except Exception as e:
            raise RuntimeError(f"OCR extraction failed: {str(e)}")
    
    def _classify_element_type(self, text: str, width: int, height: int) -> ElementType:
        """
        Classify UI element type based on text content and dimensions.
        ONLY uses visible information - no guessing.
        """
        text_lower = text.lower()
        
        # Button indicators (visible text patterns)
        button_keywords = ['click', 'submit', 'send', 'save', 'cancel', 'ok', 'yes', 'no', 'apply', 'confirm']
        if any(keyword in text_lower for keyword in button_keywords):
            return ElementType.BUTTON
        
        # Link indicators (visible URL patterns)
        link_keywords = ['http://', 'https://', 'www.', '.com', '.org', '.net', '.org']
        if any(keyword in text_lower for keyword in link_keywords):
            return ElementType.LINK
        
        # Input field indicators (visible placeholder-like text)
        input_keywords = ['enter', 'search', 'type', 'password', 'email', 'username']
        if any(keyword in text_lower for keyword in input_keywords) and height < 50:
            return ElementType.INPUT
        
        # Menu indicators (visible menu-like text)
        menu_keywords = ['file', 'edit', 'view', 'help', 'tools', 'options']
        if any(keyword in text_lower for keyword in menu_keywords) and width < 100:
            return ElementType.MENU
        
        # Icon (very small text or single character)
        if len(text) <= 2 and width < 50 and height < 50:
            return ElementType.ICON
        
        # Default to text if substantial content
        if len(text) > 10:
            return ElementType.TEXT
        
        return ElementType.UNKNOWN
    
    def detect_ui_elements(self, image: Image.Image) -> List[UIElement]:
        """
        Detect UI elements with text and bounding boxes.
        ONLY describes what is visible - no inference or guessing.
        
        Returns:
            List of UIElement objects
        """
        ocr_results = self.extract_text_ocr(image)
        
        elements = []
        for result in ocr_results:
            element_type = self._classify_element_type(
                result['text'],
                result['width'],
                result['height']
            )
            
            element = UIElement(
                text=result['text'],
                element_type=element_type,
                location=(
                    result['left'],
                    result['top'],
                    result['width'],
                    result['height']
                ),
                confidence=result['conf'] / 100.0  # Normalize to 0-1
            )
            
            elements.append(element)
        
        return elements
    
    def _generate_screen_summary(self, elements: List[UIElement], resolution: Tuple[int, int]) -> str:
        """
        Generate natural language summary of screen contents.
        ONLY describes visible elements - no interpretation.
        """
        if not elements:
            return "Screen appears to be blank or no text elements detected."
        
        # Count element types
        type_counts = {}
        for elem in elements:
            type_name = elem.element_type.value
            type_counts[type_name] = type_counts.get(type_name, 0) + 1
        
        # Get most common text snippets
        text_snippets = [elem.text for elem in elements if len(elem.text) > 3][:5]
        
        # Build summary
        summary_parts = [
            f"Screen resolution: {resolution[0]}x{resolution[1]}. ",
            f"Detected {len(elements)} UI elements. "
        ]
        
        if type_counts:
            type_summary = ", ".join([f"{count} {t}" for t, count in sorted(type_counts.items())])
            summary_parts.append(f"Element types: {type_summary}. ")
        
        if text_snippets:
            visible_text = ", ".join([f'"{t}"' for t in text_snippets])
            summary_parts.append(f"Visible text includes: {visible_text}.")
        
        return "".join(summary_parts)
    
    def analyze_screen(self, save_screenshot: bool = True) -> VisionSnapshot:
        """
        Perform complete screen analysis.
        Returns structured JSON format for planner consumption.
        
        Returns:
            VisionSnapshot with all detected information
        """
        # Capture screenshot
        screenshot, screenshot_path = self.capture_screenshot(save=save_screenshot)
        resolution = screenshot.size
        
        # Detect elements
        elements = self.detect_ui_elements(screenshot)
        
        # Generate summary
        summary = self._generate_screen_summary(elements, resolution)
        
        # Create snapshot
        snapshot = VisionSnapshot(
            timestamp=datetime.now(),
            screen_summary=summary,
            elements=elements,
            screenshot_path=screenshot_path,
            resolution=resolution
        )
        
        # Save snapshot metadata
        if save_screenshot and screenshot_path:
            metadata_path = screenshot_path.replace('.png', '_metadata.json')
            with open(metadata_path, 'w') as f:
                f.write(snapshot.to_json())
        
        return snapshot
