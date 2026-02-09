from typing import Dict, Any
from .base import Tool, ToolResult, ToolStatus
import re

try:
    import speech_recognition as sr
    import pyttsx3
    VOICE_AVAILABLE = True
except ImportError:
    VOICE_AVAILABLE = False


class VoiceIOTool(Tool):
    def __init__(self):
        super().__init__("voice")
        self.capabilities = [
            "speech_to_text",
            "text_to_speech"
        ]
        self.forbidden_actions = []
        self.trigger_patterns = [
            r'\bspeak\b',
            r'\bsay\b',
            r'\bvoice\b',
            r'\blisten\b',
            r'\bhear\b',
        ]
        self.recognizer = None
        self.tts_engine = None
        
        if VOICE_AVAILABLE:
            try:
                self.recognizer = sr.Recognizer()
                self.tts_engine = pyttsx3.init()
            except:
                pass
    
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
        if not VOICE_AVAILABLE:
            return self._failure("Voice not available. Install: pip install SpeechRecognition pyttsx3", "VOICE_MISSING")
        
        action = step.get('action', '').lower()
        
        if 'speak' in action or 'say' in action:
            return self._text_to_speech(action)
        elif 'listen' in action or 'hear' in action:
            return self._speech_to_text()
        else:
            return self._failure(f"Unsupported voice action: {action}", "UNSUPPORTED_ACTION")
    
    def _text_to_speech(self, action: str) -> ToolResult:
        if not self.tts_engine:
            return self._failure("TTS engine not initialized", "TTS_ERROR")
        
        try:
            text_match = re.search(r"(?:speak|say)\s+['\"]([^'\"]+)['\"]", action)
            if not text_match:
                parts = action.split('speak', 1)
                if len(parts) > 1:
                    text = parts[1].strip().strip('"\'')
                else:
                    parts = action.split('say', 1)
                    if len(parts) > 1:
                        text = parts[1].strip().strip('"\'')
                    else:
                        return self._failure("Could not extract text to speak", "PARSE_ERROR")
            else:
                text = text_match.group(1)
            
            self.tts_engine.say(text)
            self.tts_engine.runAndWait()
            return self._success(f"Spoke: {text}", {"text": text})
        except Exception as e:
            return self._failure(f"Text to speech failed: {str(e)}", "TTS_ERROR")
    
    def _speech_to_text(self) -> ToolResult:
        if not self.recognizer:
            return self._failure("Speech recognizer not initialized", "STT_ERROR")
        
        try:
            with sr.Microphone() as source:
                self.recognizer.adjust_for_ambient_noise(source, duration=0.5)
                audio = self.recognizer.listen(source, timeout=5, phrase_time_limit=10)
            
            text = self.recognizer.recognize_google(audio)
            return self._success(f"Heard: {text}", {"text": text})
        except sr.WaitTimeoutError:
            return self._failure("No speech detected within timeout", "TIMEOUT")
        except sr.UnknownValueError:
            return self._failure("Could not understand speech", "UNKNOWN_VALUE")
        except Exception as e:
            return self._failure(f"Speech to text failed: {str(e)}", "STT_ERROR")

