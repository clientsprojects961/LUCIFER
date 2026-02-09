# LUCIFER - Complete Setup Guide

## 🎯 Overview

This guide will help you set up LUCIFER (Local Universal Computer Intelligence Framework for Enhanced Response) on any Windows PC. Follow these steps carefully to get your AI assistant running.

---

## 📋 Prerequisites

### System Requirements
- **OS**: Windows 10 or Windows 11
- **Python**: Version 3.8 or higher (3.9+ recommended)
- **RAM**: Minimum 4GB (8GB+ recommended for better performance)
- **Storage**: At least 2GB free space
- **Internet**: Required for initial setup and Ollama model downloads

---

## 🔧 Step 1: Install Python

### Download Python
1. Visit: https://www.python.org/downloads/
2. Download Python 3.11 or 3.12 (latest stable version)
3. **IMPORTANT**: During installation, check the box **"Add Python to PATH"**
4. Click "Install Now"
5. Verify installation by opening Command Prompt and typing:
   ```bash
   python --version
   ```
   You should see something like: `Python 3.11.x`

### Alternative: Using Microsoft Store
1. Open Microsoft Store
2. Search for "Python 3.11" or "Python 3.12"
3. Click "Install"
4. Verify: `python --version`

---

## 🚀 Step 2: Install Ollama (LLM Backend)

### Download Ollama
1. Visit: https://ollama.ai/download
2. Download **Ollama for Windows**
3. Run the installer (`OllamaSetup.exe`)
4. Follow the installation wizard
5. Ollama will start automatically

### Verify Ollama Installation
1. Open Command Prompt
2. Type:
   ```bash
   ollama --version
   ```
3. You should see version information

### Install Required Models
Open Command Prompt and run these commands one by one:

```bash
# Install Llama 3.1 (8B) - Recommended
ollama pull llama3.1:8b

# OR Install Mistral (Alternative)
ollama pull mistral:latest

# OR Install Llama 2 (Fallback)
ollama pull llama2
```

**Note**: The first model download may take 5-15 minutes depending on your internet speed.

### Verify Model Installation
```bash
ollama list
```
You should see your installed models listed.

### Start Ollama Server
```bash
ollama serve
```
**Keep this window open** - Ollama must be running for LUCIFER to work.

---

## 📦 Step 3: Install Python Dependencies

### Navigate to Project Directory
1. Open Command Prompt or PowerShell
2. Navigate to the LUCIFER project folder:
   ```bash
   cd "C:\Users\YourUsername\Desktop\Lucifer By Adarsh Sinha"
   ```
   (Replace with your actual path)

### Install Required Packages
Run these commands one by one:

```bash
# Core dependencies
pip install requests
pip install pyttsx3
pip install pyautogui
pip install Pillow

# OCR and Vision (Optional but recommended)
pip install pytesseract
pip install opencv-python

# Browser automation (if using Playwright - optional)
pip install playwright
playwright install chromium

# Speech recognition (Optional)
pip install SpeechRecognition
pip install pyaudio

# Memory and storage
pip install numpy
```

### Install All at Once (Alternative)
Create a file named `requirements.txt` in the project root with this content:

```
requests>=2.31.0
pyttsx3>=2.90
pyautogui>=0.9.54
Pillow>=10.0.0
pytesseract>=0.3.10
opencv-python>=4.8.0
numpy>=1.24.0
SpeechRecognition>=3.10.0
pyaudio>=0.2.11
```

Then install everything:
```bash
pip install -r requirements.txt
```

---

## 🔍 Step 4: Install Tesseract OCR (For Screen Reading)

### Download Tesseract
1. Visit: https://github.com/UB-Mannheim/tesseract/wiki
2. Download **tesseract-ocr-w64-setup-5.x.x.exe** (latest version)
3. Run the installer
4. **IMPORTANT**: Remember the installation path (usually `C:\Program Files\Tesseract-OCR`)
5. During installation, check "Add to PATH" if available

### Add Tesseract to PATH (If not done automatically)
1. Press `Win + R`, type `sysdm.cpl`, press Enter
2. Go to "Advanced" tab → "Environment Variables"
3. Under "System Variables", find "Path" → Click "Edit"
4. Click "New" → Add: `C:\Program Files\Tesseract-OCR`
5. Click "OK" on all windows

### Verify Tesseract Installation
```bash
tesseract --version
```

---

## 🎤 Step 5: Configure Voice (Text-to-Speech)

### Windows TTS Setup
LUCIFER uses `pyttsx3` which works with Windows built-in voices. No additional setup needed!

### Test Voice
```bash
python -c "import pyttsx3; engine = pyttsx3.init(); engine.say('Hello, I am Lucifer'); engine.runAndWait()"
```

If you hear "Hello, I am Lucifer", voice is working!

---

## 🖥️ Step 6: Configure Screen Control

### PyAutoGUI Setup
PyAutoGUI should work out of the box on Windows. Test it:

```bash
python -c "import pyautogui; print('Screen size:', pyautogui.size())"
```

### Enable Failsafe
PyAutoGUI has a failsafe feature: move mouse to top-left corner to abort. This is enabled by default.

---

## 🌐 Step 7: Browser Setup

### Default Browser
LUCIFER uses Python's `webbrowser` module which uses your default Windows browser.

### Set Default Browser
1. Press `Win + I` → Go to "Apps" → "Default apps"
2. Set your preferred browser (Chrome, Edge, Firefox) as default

### Test Browser
```bash
python -c "import webbrowser; webbrowser.open('https://www.google.com')"
```

---

## ✅ Step 8: Verify Installation

### Quick Test Script
Create a file `test_setup.py`:

```python
import sys

print("Testing LUCIFER Setup...")
print("=" * 50)

# Test Python
print(f"✓ Python: {sys.version}")

# Test Ollama connection
try:
    import requests
    response = requests.get("http://localhost:11434/api/tags", timeout=2)
    if response.status_code == 200:
        models = [m['name'] for m in response.json().get('models', [])]
        print(f"✓ Ollama: Connected (Models: {', '.join(models[:3])})")
    else:
        print("✗ Ollama: Not responding")
except:
    print("✗ Ollama: Not running or not installed")

# Test dependencies
deps = {
    'requests': 'HTTP requests',
    'pyttsx3': 'Text-to-speech',
    'pyautogui': 'Desktop control',
    'PIL': 'Image processing',
    'pytesseract': 'OCR',
}

for module, desc in deps.items():
    try:
        __import__(module)
        print(f"✓ {desc}: Installed")
    except ImportError:
        print(f"✗ {desc}: Missing")

print("=" * 50)
print("Setup test complete!")
```

Run it:
```bash
python test_setup.py
```

---

## 🚀 Step 9: Run LUCIFER

### First Time Setup
1. **Make sure Ollama is running**:
   ```bash
   ollama serve
   ```
   Keep this window open!

2. **Open a NEW Command Prompt/PowerShell window**

3. **Navigate to project directory**:
   ```bash
   cd "C:\Users\YourUsername\Desktop\Lucifer By Adarsh Sinha"
   ```

4. **Run LUCIFER**:
   ```bash
   python main.py "Open YouTube"
   ```

### Running Commands

#### Basic Usage
```bash
# Simple command
python main.py "Open YouTube"

# Search
python main.py "Search Google for Python tutorials"

# Open app
python main.py "Open Chrome"

# Describe screen
python main.py "Describe my screen"
```

#### With Flags
```bash
# Auto-execute mode
python main.py --auto "Open YouTube and play the first video"

# With memory enabled
python main.py --memory "Remember I like Python programming"

# Without critic (faster)
python main.py --no-critic "Open browser"
```

#### Interactive Mode
```bash
python main.py
```
Then type your commands when prompted.

---

## 🔧 Troubleshooting

### Problem: "Ollama API error: 404"
**Solution**:
1. Make sure Ollama is running: `ollama serve`
2. Check if model is installed: `ollama list`
3. Install model: `ollama pull llama3.1:8b`

### Problem: "ModuleNotFoundError: No module named 'X'"
**Solution**:
```bash
pip install X
```
Replace X with the missing module name.

### Problem: "Tesseract not found"
**Solution**:
1. Install Tesseract (see Step 4)
2. Add to PATH (see Step 4)
3. Restart Command Prompt

### Problem: "Voice not working"
**Solution**:
1. Test Windows TTS: Open Settings → Ease of Access → Narrator
2. Reinstall: `pip uninstall pyttsx3 && pip install pyttsx3`
3. Check Windows audio settings

### Problem: "PyAutoGUI failsafe triggered"
**Solution**:
- Move mouse away from top-left corner
- This is a safety feature - it's working correctly

### Problem: "Browser not opening"
**Solution**:
1. Set default browser in Windows Settings
2. Test: `python -c "import webbrowser; webbrowser.open('https://google.com')"`

### Problem: "Model not found"
**Solution**:
```bash
# List available models
ollama list

# Pull required model
ollama pull llama3.1:8b

# Verify
ollama list
```

---

## 📝 Project Structure

```
Lucifer By Adarsh Sinha/
├── main.py                 # Entry point
├── src/
│   ├── core/
│   │   ├── llm.py         # Ollama LLM wrapper
│   │   ├── voice.py       # Text-to-speech
│   │   └── prompts.py     # System prompts
│   ├── agents/
│   │   ├── planner.py     # Planning agent
│   │   ├── executor.py    # Execution engine
│   │   └── critic.py      # Safety critic
│   ├── tools/
│   │   ├── desktop.py     # Desktop control
│   │   ├── browser.py      # Browser automation
│   │   ├── screen.py       # Screen analysis
│   │   └── voice.py       # Voice I/O
│   ├── memory/            # Memory system
│   └── interfaces/        # Vision interface
└── SETUP_GUIDE.md         # This file
```

---

## 🎯 Quick Start Checklist

- [ ] Python 3.8+ installed
- [ ] Python added to PATH
- [ ] Ollama installed and running
- [ ] At least one model installed (llama3.1:8b recommended)
- [ ] All Python packages installed (`pip install -r requirements.txt`)
- [ ] Tesseract OCR installed (optional but recommended)
- [ ] Default browser set
- [ ] Test script passed (`python test_setup.py`)
- [ ] Ollama server running (`ollama serve`)
- [ ] First command successful (`python main.py "Open YouTube"`)

---

## 📚 Additional Resources

### Official Links
- **Python**: https://www.python.org/
- **Ollama**: https://ollama.ai/
- **PyAutoGUI Docs**: https://pyautogui.readthedocs.io/
- **Tesseract OCR**: https://github.com/tesseract-ocr/tesseract

### Model Information
- **Llama 3.1**: https://ollama.ai/library/llama3.1
- **Mistral**: https://ollama.ai/library/mistral
- **Llama 2**: https://ollama.ai/library/llama2

### Support
If you encounter issues:
1. Check the Troubleshooting section above
2. Verify all prerequisites are installed
3. Check that Ollama is running
4. Review error messages carefully

---

## 🎉 You're Ready!

Once all steps are complete, LUCIFER is ready to use. Start with simple commands and gradually try more complex tasks.

**Example First Commands**:
```bash
python main.py "Open YouTube"
python main.py "Describe my screen"
python main.py "Search Google for weather"
```

Enjoy your AI assistant! 🤖✨

---

## 📄 License & Credits

**Project**: LUCIFER - Local Universal Computer Intelligence Framework for Enhanced Response
**Created by**: Adarsh Sinha
**Version**: 1.0

---

*Last Updated: 2024*

