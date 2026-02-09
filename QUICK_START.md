# LUCIFER - Quick Start Guide

## ⚡ 5-Minute Setup

### Step 1: Install Python
1. Download: https://www.python.org/downloads/
2. **Check "Add Python to PATH"** during installation
3. Verify: `python --version`

### Step 2: Install Ollama
1. Download: https://ollama.ai/download
2. Install and run: `ollama serve`
3. Install model: `ollama pull llama3.1:8b`

### Step 3: Install Dependencies
```bash
pip install -r requirements.txt
```

### Step 4: Test Setup
```bash
python test_setup.py
```

### Step 5: Run LUCIFER
```bash
# Keep Ollama running in one terminal:
ollama serve

# In another terminal, run:
python main.py "Open YouTube"
```

## 🎯 Common Commands

```bash
# Open browser
python main.py "Open Chrome"

# Search
python main.py "Search Google for Python"

# YouTube
python main.py "Open YouTube and play the first video"

# Screen analysis
python main.py "Describe my screen"
```

## ❗ Troubleshooting

**Ollama not found?**
- Make sure `ollama serve` is running
- Check: `ollama list`

**Module not found?**
- Run: `pip install -r requirements.txt`

**Need help?**
- See `SETUP_GUIDE.md` for detailed instructions

---

**Ready?** Run: `python main.py "Open YouTube"` 🚀

