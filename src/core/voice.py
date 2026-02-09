try:
    import pyttsx3
    VOICE_AVAILABLE = True
except ImportError:
    VOICE_AVAILABLE = False

_tts_engine = None
_voice_enabled = True

def _init_engine():
    global _tts_engine
    if VOICE_AVAILABLE and _tts_engine is None and _voice_enabled:
        try:
            _tts_engine = pyttsx3.init()
            _tts_engine.setProperty('rate', 180)
            _tts_engine.setProperty('volume', 0.9)
        except Exception as e:
            _tts_engine = None

def say(text: str, async_mode: bool = False):
    if not text or not text.strip() or not _voice_enabled:
        return
    _init_engine()
    if _tts_engine:
        try:
            clean_text = text.replace('🔊', '').replace('✅', '').replace('❌', '').replace('⚙️', '').replace('🚀', '').replace('🛑', '').strip()
            if clean_text:
                _tts_engine.say(clean_text)
                if not async_mode:
                    _tts_engine.runAndWait()
        except Exception:
            pass

def enable_voice():
    global _voice_enabled
    _voice_enabled = True

def disable_voice():
    global _voice_enabled
    _voice_enabled = False

