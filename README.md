# 🤖 LUCIFER - Advanced Desktop AI Assistant

**Local Universal Computer Intelligence Framework for Enhanced Response**

A fully autonomous Windows desktop AI assistant that can control your computer, browse the web, analyze screens, and communicate via voice.

---

## ✨ Features

- 🎤 **Voice Communication** - Speaks all actions aloud using text-to-speech
- 🖥️ **Desktop Control** - Full mouse and keyboard automation
- 🌐 **Browser Automation** - Open URLs, search, click, play videos
- 👁️ **Screen Awareness** - OCR, screenshot, screen analysis
- 🧠 **Smart Planning** - AI-powered task planning and execution
- 🛡️ **Safety Checks** - Built-in safety critic for dangerous operations
- 💾 **Memory System** - Optional short-term and long-term memory

---

## 🚀 Quick Start

### Prerequisites
- Windows 10/11
- Python 3.8+
- Ollama installed

### Installation (5 minutes)

1. **Install Python**
   - Download: https://www.python.org/downloads/
   - **Check "Add Python to PATH"** during installation

2. **Install Ollama**
   - Download: https://ollama.ai/download
   - Run: `ollama serve`
   - Install model: `ollama pull llama3.1:8b`

3. **Install Dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Test Setup**
   ```bash
   python test_setup.py
   ```

5. **Run LUCIFER**
   ```bash
   python main.py "Open YouTube"
   ```

---

## 📖 Documentation

- **[SETUP_GUIDE.md](SETUP_GUIDE.md)** - Complete installation guide
- **[QUICK_START.md](QUICK_START.md)** - 5-minute quick start
- **[requirements.txt](requirements.txt)** - Python dependencies

---

## 💡 Usage Examples

```bash
# Open browser
python main.py "Open Chrome"

# Search Google
python main.py "Search Google for Python tutorials"

# YouTube automation
python main.py "Open YouTube and play the first video"

# Screen analysis
python main.py "Describe my screen"

# With memory
python main.py --memory "Remember I like Python"

# Auto-execute mode
python main.py --auto "Open YouTube"
```

---

## 🛠️ Requirements

### Essential
- Python 3.8+
- Ollama
- requests
- pyttsx3
- pyautogui
- Pillow

### Optional (for advanced features)
- pytesseract (OCR)
- opencv-python (Vision)
- SpeechRecognition (Voice input)

---

## 📁 Project Structure

```
Lucifer By Adarsh Sinha/
├── main.py              # Entry point
├── src/
│   ├── core/           # Core functionality
│   ├── agents/         # AI agents (planner, executor, critic)
│   ├── tools/          # Desktop tools
│   └── memory/         # Memory system
├── SETUP_GUIDE.md      # Detailed setup instructions
├── QUICK_START.md      # Quick start guide
├── requirements.txt     # Python dependencies
└── test_setup.py       # Setup verification script
```

---

## 🔧 Troubleshooting

**Ollama not found?**
- Make sure `ollama serve` is running
- Check: `ollama list`

**Module not found?**
- Run: `pip install -r requirements.txt`

**Need detailed help?**
- See [SETUP_GUIDE.md](SETUP_GUIDE.md) for complete troubleshooting

---

## ⚠️ Important Notes

- **Ollama must be running** before using LUCIFER
- Keep `ollama serve` running in a separate terminal
- First model download may take 5-15 minutes
- Some features require additional setup (see SETUP_GUIDE.md)

---

## 📝 License

Created by Adarsh Sinha

---

## 🎯 Getting Started

1. Read [QUICK_START.md](QUICK_START.md) for 5-minute setup
2. Follow [SETUP_GUIDE.md](SETUP_GUIDE.md) for detailed instructions
3. Run `python test_setup.py` to verify installation
4. Start using: `python main.py "Open YouTube"`

---

**Ready to begin?** Check out [QUICK_START.md](QUICK_START.md) 🚀

