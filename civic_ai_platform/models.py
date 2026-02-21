"""
Local Model Integration Module
Supports Llama3:8b for text processing and LLaVA:7b for image analysis
"""

import requests
import json
import base64
import os
from typing import Dict, Optional, Tuple


class LocalModelClient:
    """
    Client for interacting with locally installed models via Ollama.
    Supports both text (Llama3:8b) and vision (LLaVA:7b) models.
    """
    
    def __init__(self, base_url: str = "http://localhost:11434"):
        """
        Initialize the local model client.
        
        Args:
            base_url: Base URL for Ollama API (default: http://localhost:11434)
        """
        self.base_url = base_url
        self.llama_model = "llama3:8b"
        self.llava_model = "llava"  # Use default llava (works with llava, llava:7b)
        self.timeout = 12  # seconds - reduced for faster response
        
    def _check_ollama_connection(self) -> bool:
        """Check if Ollama is running and accessible."""
        try:
            response = requests.get(f"{self.base_url}/api/tags", timeout=5)
            return response.status_code == 200
        except:
            return False

    def _get_vision_model_name(self) -> Optional[str]:
        """Get the first available LLaVA/vision model name from Ollama (avoids 404 from wrong tag)."""
        try:
            response = requests.get(f"{self.base_url}/api/tags", timeout=5)
            if response.status_code != 200:
                return None
            data = response.json()
            for model in data.get("models", []):
                name = (model.get("name") or model.get("model") or "").lower()
                if "llava" in name:
                    return model.get("name") or model.get("model")
            return None
        except Exception:
            return None
    
    def classify_complaint(self, description: str) -> Dict[str, str]:
        """
        Classify a civic complaint using Llama3:8b.
        
        Args:
            description: The complaint description text
            
        Returns:
            Dictionary with 'category' and 'priority' keys
        """
        if not self._check_ollama_connection():
            print("Warning: Ollama not accessible, using fallback classification")
            return {"category": "other", "priority": "Low"}
        
        prompt = f"""Classify this civic complaint and determine its priority:

"{description}"

Return ONLY valid JSON in this exact format (no markdown, no code blocks, just the JSON):
{{
    "category": "one of: pothole, garbage, water leakage, drainage, traffic, other",
    "priority": "Low, Medium, or High"
}}

Consider:
- Category: Match to the most specific category (pothole, garbage, water leakage, drainage, traffic, or other)
- Priority: High for safety issues, Medium for significant inconvenience, Low for minor issues

JSON:"""
        
        try:
            payload = {
                "model": self.llama_model,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.3,
                    "top_p": 0.9,
                    "num_predict": 80
                }
            }
            
            response = requests.post(
                f"{self.base_url}/api/generate",
                json=payload,
                timeout=10
            )
            
            if response.status_code != 200:
                print(f"Error: Ollama API returned status {response.status_code}")
                return {"category": "other", "priority": "Low"}
            
            result = response.json()
            content = result.get("response", "")
            
            # Extract JSON from response
            start = content.find("{")
            end = content.rfind("}") + 1
            
            if start == -1 or end == 0:
                print("Warning: Could not parse JSON from model response")
                return {"category": "other", "priority": "Low"}
            
            json_str = content[start:end]
            parsed = json.loads(json_str)
            
            return {
                "category": parsed.get("category", "other").lower(),
                "priority": parsed.get("priority", "Low")
            }
            
        except json.JSONDecodeError as e:
            print(f"JSON decode error: {e}")
            return {"category": "other", "priority": "Low"}
        except requests.exceptions.RequestException as e:
            print(f"Request error: {e}")
            return {"category": "other", "priority": "Low"}
        except Exception as e:
            print(f"Unexpected error in classification: {e}")
            return {"category": "other", "priority": "Low"}
    
    def analyze_image(self, image_path: str, question: Optional[str] = None) -> str:
        """
        Analyze an image using LLaVA:7b.
        
        Args:
            image_path: Path to the image file
            question: Optional question about the image. If None, uses default complaint analysis prompt
            
        Returns:
            Analysis text describing what's in the image
        """
        if not self._check_ollama_connection():
            return "Image analysis unavailable: Ollama not accessible"
        
        if not os.path.exists(image_path):
            return "Image file not found"
        
        # Read and encode image
        try:
            with open(image_path, "rb") as image_file:
                image_data = base64.b64encode(image_file.read()).decode('utf-8')
        except Exception as e:
            return f"Error reading image: {str(e)}"
        
        # Default question for complaint analysis
        if question is None:
            question = """Analyze this image of a civic complaint. Describe:
1. What type of issue is visible (pothole, garbage, water leakage, drainage, traffic, or other)?
2. What is the severity level (Low, Medium, or High)?
3. Any relevant details that would help classify this complaint.

Be concise and specific."""
        
        # Use discovered vision model first (avoids 404 from wrong tag), then fallbacks
        vision_model = self._get_vision_model_name()
        seen = set()
        models_to_try = []
        for m in [vision_model, self.llava_model, "llava:7b", "llava", "llava:latest"]:
            if m and m not in seen:
                seen.add(m)
                models_to_try.append(m)
        last_error = ""
        for model_name in models_to_try:
            try:
                payload = {
                    "model": model_name,
                    "prompt": question,
                    "images": [image_data],
                    "stream": False,
                    "options": {"temperature": 0.2, "num_predict": 150}
                }
                response = requests.post(
                    f"{self.base_url}/api/generate",
                    json=payload,
                    timeout=30
                )
                if response.status_code == 200:
                    result = response.json()
                    return result.get("response", "No analysis available")
                if response.status_code == 404:
                    last_error = "Model not found. Run: ollama pull llava"
                    continue
                if response.status_code == 500:
                    # Try /api/chat (some Ollama versions use it for vision)
                    chat_payload = {
                        "model": model_name,
                        "messages": [{"role": "user", "content": question, "images": [image_data]}],
                        "stream": False,
                    }
                    chat_resp = requests.post(f"{self.base_url}/api/chat", json=chat_payload, timeout=30)
                    if chat_resp.status_code == 200:
                        chat_data = chat_resp.json()
                        msg = chat_data.get("message", {})
                        content = msg.get("content", "").strip()
                        if content:
                            return content
                    last_error = "Ollama error 500. Try: ollama pull llava (or use a smaller image)."
                    continue
                last_error = f"Ollama returned {response.status_code}"
            except requests.exceptions.Timeout:
                last_error = "Ollama timed out. Ensure LLaVA is loaded: ollama run llava"
                break
            except requests.exceptions.ConnectionError:
                return "Ollama not reachable - start it with: ollama serve"
            except Exception as e:
                last_error = str(e)
        return f"Image analysis failed: {last_error or 'No LLaVA model found. Run: ollama pull llava'}"
    
    def analyze_complaint_with_image(self, description: str, image_path: str) -> Dict[str, str]:
        """
        Analyze a complaint using both text description and image.
        Combines Llama3:8b text classification with LLaVA:7b image analysis.
        
        Args:
            description: The complaint description text
            image_path: Path to the uploaded image
            
        Returns:
            Dictionary with 'category', 'priority', and 'image_analysis' keys
        """
        # Get text classification
        text_result = self.classify_complaint(description)
        
        # Get image analysis
        image_analysis = self.analyze_image(image_path)
        
        # Combine results - image analysis can override or enhance text classification
        # For now, we'll use text classification but include image analysis for context
        result = {
            "category": text_result.get("category", "other"),
            "priority": text_result.get("priority", "Low"),
            "image_analysis": image_analysis
        }
        
        # If image analysis suggests a different category, we could use it
        # This is a simple heuristic - you can make it more sophisticated
        image_lower = image_analysis.lower()
        if "pothole" in image_lower or "road" in image_lower:
            result["category"] = "pothole"
        elif "garbage" in image_lower or "trash" in image_lower or "waste" in image_lower:
            result["category"] = "garbage"
        elif "water" in image_lower and ("leak" in image_lower or "leakage" in image_lower):
            result["category"] = "water leakage"
        elif "drain" in image_lower or "sewage" in image_lower:
            result["category"] = "drainage"
        elif "traffic" in image_lower:
            result["category"] = "traffic"
        
        # Adjust priority based on image analysis keywords
        if "high" in image_lower or "severe" in image_lower or "urgent" in image_lower:
            result["priority"] = "High"
        elif "medium" in image_lower or "moderate" in image_lower:
            if result["priority"] == "Low":
                result["priority"] = "Medium"
        
        return result
    
    def chat_assistant(self, user_message: str) -> str:
        """
        Answer user queries in the AI Assistant chatbot using Llama3:8b.
        
        Args:
            user_message: The user's question or message
            
        Returns:
            The AI's response text
        """
        if not self._check_ollama_connection():
            return "I'm currently offline. Please try again later when Ollama is running."
        
        system_context = """You are the AI Assistant for the Civic Intelligence Platform - a citizen complaint management system. Your role:
- Introduce yourself as the AI Assistant for civic complaints
- Help users file complaints, understand categories, check status
- Categories: Pothole (Road Maintenance), Garbage (Sanitation), Water leakage, Drainage, Traffic
- Users go to "Raise Complaint" to submit, "My Complaints" to track status
- Be concise, friendly, and helpful (2-3 sentences usually)
- If asked who you are: say you are the AI Assistant for the Civic Intelligence Platform, helping citizens report and track civic issues"""
        
        prompt = f"""{system_context}

User: {user_message}

Assistant:"""
        
        try:
            payload = {
                "model": self.llama_model,
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": 0.7, "num_predict": 100}
            }
            response = requests.post(
                f"{self.base_url}/api/generate",
                json=payload,
                timeout=8
            )
            if response.status_code != 200:
                return "Sorry, I couldn't process that. Please try again."
            result = response.json()
            reply = result.get("response", "").strip()
            return reply if reply else "How can I help you with civic complaints today?"
        except Exception as e:
            print(f"Chat assistant error: {e}")
            return "Sorry, I'm having trouble responding. Please try again."

    def check_genuineness(self, description: str, has_image: bool = False, has_location: bool = False) -> bool:
        """
        Check if a complaint appears genuine using Llama3.
        Returns True if genuine, False otherwise.
        """
        if not self._check_ollama_connection():
            return True  # Assume genuine if AI unavailable
        prompt = f"""Classify this civic complaint as GENUINE or FAKE. Consider: Is it a real civic issue? Is it specific? Does it have location/photo evidence?
Description: "{description[:500]}"
Has image: {has_image}. Has GPS location: {has_location}.
Reply with ONLY one word: GENUINE or FAKE"""
        try:
            payload = {
                "model": self.llama_model,
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": 0.2, "num_predict": 10}
            }
            response = requests.post(
                f"{self.base_url}/api/generate",
                json=payload,
                timeout=8
            )
            if response.status_code != 200:
                return True
            result = response.json()
            text = (result.get("response", "") or "").strip().upper()
            return "GENUINE" in text
        except Exception:
            return True


# Global instance
_model_client = None

def get_model_client() -> LocalModelClient:
    """Get or create the global model client instance."""
    global _model_client
    if _model_client is None:
        _model_client = LocalModelClient()
    return _model_client
