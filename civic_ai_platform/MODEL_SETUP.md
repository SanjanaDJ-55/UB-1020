# Local Model Integration Guide

This guide explains how to integrate and use Llama3:8b and LLaVA:7b models in the Civic AI Platform.

## Prerequisites

1. **Ollama installed** on your system
   - Download from: https://ollama.ai
   - Ensure Ollama is running (usually runs as a service on port 11434)

2. **Models pulled** via Ollama:
   ```bash
   ollama pull llama3:8b
   ollama pull llava:7b
   ```

## Verification

To verify your models are installed and accessible:

```bash
# Check if Ollama is running
curl http://localhost:11434/api/tags

# Or using Ollama CLI
ollama list
```

You should see both `llama3:8b` and `llava:7b` in the list.

## How It Works

### Architecture

1. **Text Classification (Llama3:8b)**
   - Used for analyzing complaint descriptions
   - Classifies complaints into categories (pothole, garbage, water leakage, drainage, traffic, other)
   - Determines priority levels (Low, Medium, High)

2. **Image Analysis (LLaVA:7b)**
   - Used when users upload images with complaints
   - Analyzes the image content to identify the type of issue
   - Can override or enhance text-based classification

### Integration Points

- **`models.py`**: Contains the `LocalModelClient` class that handles all model interactions
- **`app.py`**: Updated `classify()` function now uses local models instead of Groq API
- **Submit Route**: Automatically uses image analysis when images are uploaded

## Configuration

The default configuration assumes Ollama is running on `http://localhost:11434`. 

If your Ollama instance is running on a different host/port, you can modify the `LocalModelClient` initialization in `models.py`:

```python
model_client = LocalModelClient(base_url="http://your-host:port")
```

## Usage Examples

### Text-Only Classification

When a user submits a complaint with only text:

```python
result = classify("There's a huge pothole on Main Street")
# Returns: {"category": "pothole", "priority": "High"}
```

### Text + Image Classification

When a user submits a complaint with both text and image:

```python
result = classify("Road issue", image_path="uploads/complaint_image.jpg")
# Returns: {
#     "category": "pothole",
#     "priority": "High",
#     "image_analysis": "The image shows a large pothole..."
# }
```

## Troubleshooting

### Model Not Found

If you get errors about models not being found:

```bash
# Pull the models again
ollama pull llama3:8b
ollama pull llava:7b

# Verify they're available
ollama list
```

### Connection Errors

If you see "Ollama not accessible" errors:

1. Check if Ollama is running:
   ```bash
   # Windows
   Get-Service ollama
   
   # Linux/Mac
   systemctl status ollama
   ```

2. Verify the API endpoint:
   ```bash
   curl http://localhost:11434/api/tags
   ```

3. Check firewall settings - port 11434 should be accessible

### Slow Responses

- First request may be slow as models load into memory
- Subsequent requests should be faster
- Consider increasing timeout in `models.py` if needed:
  ```python
  self.timeout = 120  # Increase from 60 seconds
  ```

### Fallback Behavior

If Ollama is not accessible, the system will:
- Fall back to keyword-based classification
- Return default category "other" and priority "Low"
- Continue functioning without AI features

## Performance Considerations

- **Memory**: Ensure your system has enough RAM (8GB+ recommended for both models)
- **GPU**: Models will use GPU if available, otherwise CPU (slower)
- **First Request**: May take 10-30 seconds as models load
- **Subsequent Requests**: Should be faster (2-10 seconds depending on hardware)

## API Endpoints

The integration uses Ollama's REST API:

- **Text Generation**: `POST http://localhost:11434/api/generate`
- **Model List**: `GET http://localhost:11434/api/tags`

## Testing

To test the integration:

```python
from models import get_model_client

client = get_model_client()

# Test text classification
result = client.classify_complaint("There's garbage everywhere on the street")
print(result)

# Test image analysis (if you have a test image)
result = client.analyze_image("path/to/test_image.jpg")
print(result)
```

## Migration from Groq API

The code has been updated to use local models by default. The old Groq API integration has been replaced. If you need to switch back temporarily, you can:

1. Comment out the `from models import get_model_client` line
2. Uncomment the old Groq API code
3. Restore the original `classify()` function

However, using local models provides:
- ✅ No API costs
- ✅ Better privacy (data stays local)
- ✅ No rate limits
- ✅ Works offline
