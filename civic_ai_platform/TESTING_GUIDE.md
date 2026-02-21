# Testing Guide - Model Integration

## Quick Start Testing

### Step 1: Verify Ollama is Running

Open PowerShell or Command Prompt and run:

```bash
ollama list
```

You should see `llama3:8b` and `llava:7b` in the list. If not, install them:

```bash
ollama pull llama3:8b
ollama pull llava:7b
```

### Step 2: Run the Test Script

Navigate to your project directory:

```bash
cd "c:\Users\Rishika\Pictures\Screenshots\Civic_Smart\samruddhi\civic_ai_platform"
```

Activate your virtual environment (if using one):

```bash
# Windows
.\venv\Scripts\activate

# Or if venv is in a different location
venv\Scripts\activate
```

Run the test script:

```bash
python test_models.py
```

This will test:
- ✅ Ollama connection
- ✅ Model availability
- ✅ Text classification (5 test cases)
- ✅ Image analysis (if images are available)

### Step 3: Test Through Web Interface

1. Start your Flask app:

```bash
python app.py
```

2. Open your browser and go to: `http://localhost:5000`

3. **Test Text Classification:**
   - Log in or register
   - Submit a complaint with text only (e.g., "There's a huge pothole on Main Street")
   - Check the response - it should show category and priority from Llama3:8b

4. **Test Image Analysis:**
   - Submit a complaint with both text AND an image
   - The system will use both Llama3:8b (text) and LLaVA:7b (image)
   - Check the response - it should include `image_analysis` field

## Manual Python Testing

You can also test directly in Python:

```python
# Open Python in your project directory
python

# Then run:
from models import get_model_client

client = get_model_client()

# Test text classification
result = client.classify_complaint("There's garbage piling up on the street")
print(result)
# Expected: {'category': 'garbage', 'priority': 'Medium' or 'High'}

# Test image analysis (if you have an image)
result = client.analyze_image("uploads/your_image.jpg")
print(result)
```

## What to Look For

### ✅ Success Indicators:

1. **Test Script Output:**
   - "✅ Ollama is accessible"
   - "✅ llama3:8b is available"
   - "✅ llava:7b is available"
   - Categories and priorities returned for test cases

2. **Web Interface:**
   - Complaints are classified correctly
   - Priorities are assigned (Low/Medium/High)
   - Image analysis appears when images are uploaded

### ❌ Common Issues:

1. **"Ollama not accessible"**
   - Solution: Make sure Ollama service is running
   - Check: `Get-Service ollama` (Windows) or `systemctl status ollama` (Linux)

2. **"Model not found"**
   - Solution: Run `ollama pull llama3:8b` and `ollama pull llava:7b`

3. **Slow responses**
   - Normal: First request takes 10-30 seconds (model loading)
   - Subsequent requests should be faster (2-10 seconds)

4. **Connection timeout**
   - Check if Ollama is on a different port
   - Update `base_url` in `models.py` if needed

## Testing Checklist

- [ ] Ollama is installed and running
- [ ] Both models are pulled (`ollama list` shows them)
- [ ] Test script runs without errors
- [ ] Text classification works (test script passes)
- [ ] Flask app starts without errors
- [ ] Web interface can submit text-only complaints
- [ ] Web interface can submit complaints with images
- [ ] Image analysis appears in responses

## Next Steps

Once testing is successful:
1. The integration is complete and ready to use
2. Users can submit complaints with or without images
3. The system will automatically use the appropriate models
4. Check `MODEL_SETUP.md` for advanced configuration
