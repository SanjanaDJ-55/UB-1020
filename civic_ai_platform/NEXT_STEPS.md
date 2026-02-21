# What to Do After the Model Integration Test

After you run `python test_models.py`, follow these steps.

---

## If the test passed

### 1. Start the Civic AI Platform

```bash
cd "c:\Users\Rishika\Pictures\Screenshots\Civic_Smart\samruddhi\civic_ai_platform"
```

**Option A – Without activating venv (easiest on Windows)**  
If `.\venv\Scripts\activate` fails (path not found), skip it. From the project folder run:

```bash
pip install -r requirements.txt
python app.py
```

**Option B – With a Windows virtual environment**  
If you want to use a venv, create one on Windows and activate it:

```bash
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

**Option C – Existing venv has `bin` (Linux/Mac style)**  
If this project’s venv was created on Linux/Mac, it has `venv\bin\` not `venv\Scripts\`. On Windows you can’t activate it; use Option A or B instead.

### 2. Open the app in your browser

- Go to: **http://localhost:5000**
- Or: **http://127.0.0.1:5000**

### 3. Try the integrated models

| Action | What happens |
|--------|----------------|
| **Register / Log in** | Create an account or sign in. |
| **Submit a text-only complaint** | Llama3:8b classifies it (category + priority). |
| **Submit a complaint with an image** | Llama3:8b + LLaVA:7b run; you get category, priority, and image analysis. |
| **View your complaints** | See status and assigned department. |

### 4. Keep Ollama running

- Ollama must be running whenever you use the app.
- You can leave it running in the background or start it before using the app.

---

## If the test failed

| Issue | What to do |
|-------|------------|
| **Ollama not accessible** | Start Ollama (e.g. open the Ollama app or run `ollama serve`). |
| **llama3:8b or llava:7b not found** | Run: `ollama pull llama3:8b` and `ollama pull llava:7b`. |
| **ModuleNotFoundError** | Install deps: `pip install -r requirements.txt`. |
| **Connection / timeout** | Check that nothing else is using port 11434; restart Ollama. |

Then run `python test_models.py` again.

---

## Quick checklist

- [ ] `python test_models.py` runs without errors
- [ ] Ollama is running (`ollama list` works)
- [ ] `python app.py` starts without errors
- [ ] Opened http://localhost:5000 in the browser
- [ ] Submitted at least one complaint (text-only or with image)

---

## Summary

1. Run **`python app.py`**.
2. Open **http://localhost:5000**.
3. Log in, submit complaints (with or without images), and confirm category/priority (and image analysis when you upload a photo).

That’s it. The app is now using your local Llama3:8b and LLaVA:7b models.
