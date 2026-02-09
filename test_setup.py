import sys

print("Testing LUCIFER Setup...")
print("=" * 50)

# Test Python
print(f"✓ Python: {sys.version.split()[0]}")

# Test Ollama connection
try:
    import requests
    response = requests.get("http://localhost:11434/api/tags", timeout=2)
    if response.status_code == 200:
        models = [m['name'] for m in response.json().get('models', [])]
        print(f"✓ Ollama: Connected (Models: {', '.join(models[:3])})")
    else:
        print("✗ Ollama: Not responding")
except Exception as e:
    print(f"✗ Ollama: Not running or not installed ({str(e)[:50]})")

# Test dependencies
deps = {
    'requests': 'HTTP requests',
    'pyttsx3': 'Text-to-speech',
    'pyautogui': 'Desktop control',
    'PIL': 'Image processing',
}

try:
    import pytesseract
    print("✓ OCR (pytesseract): Installed")
except ImportError:
    print("✗ OCR (pytesseract): Missing (optional)")

try:
    import cv2
    print("✓ OpenCV: Installed")
except ImportError:
    print("✗ OpenCV: Missing (optional)")

try:
    import speech_recognition
    print("✓ Speech Recognition: Installed")
except ImportError:
    print("✗ Speech Recognition: Missing (optional)")

for module, desc in deps.items():
    try:
        __import__(module)
        print(f"✓ {desc}: Installed")
    except ImportError:
        print(f"✗ {desc}: Missing")

# Test Tesseract
try:
    import pytesseract
    pytesseract.get_tesseract_version()
    print("✓ Tesseract OCR: Found")
except:
    print("✗ Tesseract OCR: Not found (optional)")

# Test pyautogui
try:
    import pyautogui
    size = pyautogui.size()
    print(f"✓ Screen Control: Working (Screen: {size.width}x{size.height})")
except Exception as e:
    print(f"✗ Screen Control: Error ({str(e)[:50]})")

# Test voice
try:
    import pyttsx3
    engine = pyttsx3.init()
    print("✓ Voice Engine: Initialized")
except Exception as e:
    print(f"✗ Voice Engine: Error ({str(e)[:50]})")

print("=" * 50)
print("Setup test complete!")
print("\nIf all items show ✓, you're ready to run LUCIFER!")
print("If any show ✗, install missing components using the SETUP_GUIDE.md")

