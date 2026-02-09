# src/interfaces/voice.py
"""
Voice Interface - Whisper STT + TTS
Optional voice input/output with graceful fallback to text.
"""
import os
from typing import Optional
import warnings

# Suppress warnings for optional dependencies
warnings.filterwarnings('ignore', category=UserWarning)

# Optional imports with fallback
try:
    import whisper
    WHISPER_AVAILABLE = True
except ImportError:
    WHISPER_AVAILABLE = False

try:
    import pyttsx3
    TTS_AVAILABLE = True
except ImportError:
    TTS_AVAILABLE = False

try:
    import pyaudio
    import wave
    AUDIO_AVAILABLE = True
except ImportError:
    AUDIO_AVAILABLE = False


class VoiceInterface:
    """Voice-based interface with Whisper STT and TTS."""
    
    def __init__(self, 
                 enable_stt: bool = True,
                 enable_tts: bool = True,
                 whisper_model: str = "base",
                 fallback_to_text: bool = True):
        """
        Initialize voice interface.
        
        Args:
            enable_stt: Enable speech-to-text
            enable_tts: Enable text-to-speech
            whisper_model: Whisper model size (tiny, base, small, medium, large)
            fallback_to_text: Fallback to text input if voice fails
        """
        self.enable_stt = enable_stt and WHISPER_AVAILABLE and AUDIO_AVAILABLE
        self.enable_tts = enable_tts and TTS_AVAILABLE
        self.fallback_to_text = fallback_to_text
        
        self.whisper_model = None
        self.tts_engine = None
        self.audio_available = AUDIO_AVAILABLE
        
        # Initialize Whisper
        if self.enable_stt:
            try:
                self.whisper_model = whisper.load_model(whisper_model)
            except Exception as e:
                self.enable_stt = False
                if not fallback_to_text:
                    raise RuntimeError(f"Whisper initialization failed: {e}")
        
        # Initialize TTS
        if self.enable_tts:
            try:
                self.tts_engine = pyttsx3.init()
                # Set reasonable defaults
                self.tts_engine.setProperty('rate', 150)
                voices = self.tts_engine.getProperty('voices')
                if voices:
                    self.tts_engine.setProperty('voice', voices[0].id)
            except Exception as e:
                self.enable_tts = False
                if not fallback_to_text:
                    warnings.warn(f"TTS initialization failed: {e}")
    
    def is_available(self) -> bool:
        """Check if voice interface is available."""
        return self.enable_stt or self.enable_tts
    
    def listen(self, timeout: float = 5.0, sample_rate: int = 16000) -> Optional[str]:
        """
        Listen for voice input and transcribe using Whisper.
        
        Args:
            timeout: Recording timeout in seconds
            sample_rate: Audio sample rate
            
        Returns:
            Transcribed text or None if failed/fallback
        """
        if not self.enable_stt:
            return None
        
        try:
            # Record audio
            audio_data = self._record_audio(timeout, sample_rate)
            if not audio_data:
                return None
            
            # Transcribe with Whisper
            result = self.whisper_model.transcribe(audio_data, language="en")
            text = result.get("text", "").strip()
            
            return text if text else None
            
        except Exception as e:
            warnings.warn(f"Voice input failed: {e}")
            return None
    
    def speak(self, text: str) -> bool:
        """
        Speak text using TTS.
        
        Args:
            text: Text to speak
            
        Returns:
            True if successful, False otherwise
        """
        if not self.enable_tts or not text:
            return False
        
        try:
            self.tts_engine.say(text)
            self.tts_engine.runAndWait()
            return True
        except Exception as e:
            warnings.warn(f"TTS failed: {e}")
            return False
    
    def _record_audio(self, timeout: float, sample_rate: int) -> Optional[str]:
        """Record audio from microphone."""
        if not self.audio_available:
            return None
        
        try:
            import pyaudio
            import wave
            import tempfile
            
            chunk = 1024
            format = pyaudio.paInt16
            channels = 1
            
            audio = pyaudio.PyAudio()
            
            stream = audio.open(
                format=format,
                channels=channels,
                rate=sample_rate,
                input=True,
                frames_per_buffer=chunk
            )
            
            frames = []
            frames_to_record = int(sample_rate / chunk * timeout)
            
            for _ in range(frames_to_record):
                data = stream.read(chunk)
                frames.append(data)
            
            stream.stop_stream()
            stream.close()
            audio.terminate()
            
            # Save to temporary file
            with tempfile.NamedTemporaryFile(delete=False, suffix='.wav') as tmp_file:
                wf = wave.open(tmp_file.name, 'wb')
                wf.setnchannels(channels)
                wf.setsampwidth(audio.get_sample_size(format))
                wf.setframerate(sample_rate)
                wf.writeframes(b''.join(frames))
                wf.close()
                return tmp_file.name
                
        except Exception as e:
            warnings.warn(f"Audio recording failed: {e}")
            return None
    
    def cleanup(self):
        """Clean up resources."""
        if self.tts_engine:
            try:
                self.tts_engine.stop()
            except:
                pass
