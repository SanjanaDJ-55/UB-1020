"""
Test script to verify Llama3:8b and LLaVA:7b integration
Run this to check if your models are working correctly
"""

import sys
import os

# Add current directory to path to ensure imports work
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    from models import get_model_client
except ImportError as e:
    print(f"❌ ERROR: Could not import models module: {e}")
    print("\nMake sure you're running this from the project directory:")
    print("  cd samruddhi/civic_ai_platform")
    print("  python test_models.py")
    sys.exit(1)

def test_text_classification():
    """Test Llama3:8b text classification"""
    print("=" * 60)
    print("Testing Llama3:8b Text Classification")
    print("=" * 60)
    
    client = get_model_client()
    
    test_cases = [
        "There's a huge pothole on Main Street causing traffic issues",
        "Garbage is piling up near the park entrance",
        "Water is leaking from a broken pipe on Oak Avenue",
        "The drainage system is blocked and flooding the street",
        "Traffic lights are not working at the intersection"
    ]
    
    for i, description in enumerate(test_cases, 1):
        print(f"\nTest Case {i}: {description}")
        print("-" * 60)
        try:
            result = client.classify_complaint(description)
            print(f"Category: {result.get('category', 'N/A')}")
            print(f"Priority: {result.get('priority', 'N/A')}")
        except Exception as e:
            print(f"ERROR: {e}")
    
    print("\n" + "=" * 60)

def test_ollama_connection():
    """Test if Ollama is accessible"""
    print("\n" + "=" * 60)
    print("Testing Ollama Connection")
    print("=" * 60)
    
    client = get_model_client()
    
    if client._check_ollama_connection():
        print("✅ Ollama is accessible")
        
        # Try to list models
        import requests
        try:
            response = requests.get(f"{client.base_url}/api/tags", timeout=5)
            if response.status_code == 200:
                models = response.json().get("models", [])
                print(f"\nAvailable models:")
                for model in models:
                    print(f"  - {model.get('name', 'Unknown')}")
                
                # Check for required models
                model_names = [m.get('name', '') for m in models]
                if 'llama3:8b' in model_names:
                    print("\n✅ llama3:8b is available")
                else:
                    print("\n⚠️  llama3:8b not found. Run: ollama pull llama3:8b")
                
                if 'llava:7b' in model_names:
                    print("✅ llava:7b is available")
                else:
                    print("⚠️  llava:7b not found. Run: ollama pull llava:7b")
        except Exception as e:
            print(f"⚠️  Could not list models: {e}")
    else:
        print("❌ Ollama is NOT accessible")
        print("\nTroubleshooting:")
        print("1. Make sure Ollama is installed and running")
        print("2. Check if Ollama service is running: Get-Service ollama (Windows)")
        print("3. Verify the API endpoint: curl http://localhost:11434/api/tags")
        print("4. If Ollama is on a different port, update base_url in models.py")
    
    print("=" * 60)

def test_image_analysis():
    """Test LLaVA:7b image analysis (if test image provided)"""
    print("\n" + "=" * 60)
    print("Testing LLaVA:7b Image Analysis")
    print("=" * 60)
    
    import os
    
    # Check if there are any images in uploads folder
    uploads_dir = "uploads"
    if os.path.exists(uploads_dir):
        images = [f for f in os.listdir(uploads_dir) 
                 if f.lower().endswith(('.png', '.jpg', '.jpeg', '.gif', '.bmp'))]
        
        if images:
            client = get_model_client()
            test_image = os.path.join(uploads_dir, images[0])
            print(f"\nTesting with image: {test_image}")
            print("-" * 60)
            
            try:
                result = client.analyze_image(test_image)
                print("Image Analysis Result:")
                print(result)
            except Exception as e:
                print(f"ERROR: {e}")
        else:
            print("No images found in uploads folder")
            print("To test image analysis, upload an image via the web interface first")
    else:
        print("Uploads folder not found")
    
    print("=" * 60)

if __name__ == "__main__":
    print("\n🧪 Model Integration Test Suite")
    print("=" * 60)
    
    # Test connection first
    test_ollama_connection()
    
    # Test text classification
    test_text_classification()
    
    # Test image analysis (if images available)
    test_image_analysis()
    
    print("\n✅ Testing complete!")
    print("\nIf you see any errors, refer to MODEL_SETUP.md for troubleshooting")
