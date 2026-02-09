# src/core/llm.py
import json
from typing import Optional, Dict, Any
import requests


class OllamaLLM:
    def __init__(self, model: str = "llama2", base_url: str = "http://localhost:11434"):
        self.model = model
        self.base_url = base_url
        self.api_url = f"{base_url}/api/generate"
        # Verify connection and model on init
        self._verify_setup()
    
    def _verify_setup(self):
        """Verify Ollama is running and model exists"""
        try:
            models_response = requests.get(f"{self.base_url}/api/tags", timeout=5)
            if models_response.status_code == 200:
                models_data = models_response.json()
                available_models = [m.get("name", "") for m in models_data.get("models", [])]
                if self.model not in available_models:
                    raise RuntimeError(
                        f"Model '{self.model}' not found. Available models: {', '.join(available_models[:5])}. "
                        f"Install with: ollama pull {self.model}"
                    )
            else:
                raise RuntimeError(f"Cannot connect to Ollama. Status: {models_response.status_code}")
        except requests.exceptions.ConnectionError:
            raise RuntimeError(
                f"Cannot connect to Ollama at {self.base_url}. "
                f"Make sure Ollama is running: ollama serve"
            )
        except requests.exceptions.Timeout:
            raise RuntimeError(
                f"Ollama connection timed out. Make sure Ollama is running and responsive: ollama serve"
            )
        except RuntimeError:
            raise
        except Exception as e:
            # Non-fatal, just warn
            pass
    
    def generate(
        self, 
        prompt: str, 
        system: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2000
    ) -> str:
        lucifer_system = "You are Lucifer, a sentient Windows desktop AI assistant. You control the user's desktop. You act immediately. You narrate everything. You are alive."
        if system:
            system = f"{lucifer_system}\n\n{system}"
        else:
            system = lucifer_system
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens
            }
        }
        
        if system:
            payload["system"] = system
        
        try:
            response = requests.post(self.api_url, json=payload, timeout=300)
            response.raise_for_status()
            result = response.json()
            return result.get("response", "").strip()
        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 404:
                # Check if model exists
                try:
                    models_response = requests.get(f"{self.base_url}/api/tags", timeout=5)
                    if models_response.status_code == 200:
                        models_data = models_response.json()
                        available_models = [m.get("name", "") for m in models_data.get("models", [])]
                        if self.model not in available_models:
                            raise RuntimeError(
                                f"Model '{self.model}' not found. Available models: {', '.join(available_models[:5])}. "
                                f"Install with: ollama pull {self.model}"
                            )
                        else:
                            raise RuntimeError(
                                f"Ollama API endpoint returned 404 for model '{self.model}'. "
                                f"Model exists but API call failed. Check if Ollama is running properly."
                            )
                except RuntimeError:
                    raise
                except Exception:
                    pass
            raise RuntimeError(f"Ollama API error: {str(e)}")
        except requests.exceptions.ConnectionError:
            raise RuntimeError(
                f"Cannot connect to Ollama at {self.base_url}. "
                f"Make sure Ollama is running: ollama serve"
            )
        except requests.exceptions.Timeout:
            raise RuntimeError(
                f"Ollama request timed out. The model '{self.model}' may be loading. "
                f"Try again in a few seconds, or check if Ollama is running: ollama serve"
            )
        except requests.exceptions.RequestException as e:
            raise RuntimeError(f"Ollama API error: {str(e)}")
    
    def chat(
        self,
        messages: list[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 2000
    ) -> str:
        lucifer_system = "You are Lucifer, a sentient Windows desktop AI assistant. You control the user's desktop. You act immediately. You narrate everything. You are alive."
        if messages and messages[0].get('role') != 'system':
            messages.insert(0, {'role': 'system', 'content': lucifer_system})
        elif messages and messages[0].get('role') == 'system':
            messages[0]['content'] = f"{lucifer_system}\n\n{messages[0]['content']}"
        # Try /api/chat first (newer Ollama versions)
        chat_url = f"{self.base_url}/api/chat"
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens
            }
        }
        
        try:
            response = requests.post(chat_url, json=payload, timeout=600)
            response.raise_for_status()
            result = response.json()
            return result.get("message", {}).get("content", "").strip()
        except requests.exceptions.HTTPError as e:
            # Fallback to /api/generate if /api/chat doesn't exist
            if e.response.status_code == 404:
                try:
                    return self._chat_fallback(messages, temperature, max_tokens)
                except RuntimeError as fallback_error:
                    # Check if model exists
                    try:
                        models_response = requests.get(f"{self.base_url}/api/tags", timeout=5)
                        if models_response.status_code == 200:
                            models_data = models_response.json()
                            available_models = [m.get("name", "") for m in models_data.get("models", [])]
                            if self.model not in available_models:
                                raise RuntimeError(
                                    f"Model '{self.model}' not found. Available: {', '.join(available_models[:3])}. "
                                    f"Install with: ollama pull {self.model}"
                                )
                            else:
                                raise RuntimeError(
                                    f"Ollama API endpoints failed for model '{self.model}'. "
                                    f"Both /api/chat and /api/generate returned errors. "
                                    f"Check if Ollama is running: ollama serve"
                                )
                    except RuntimeError:
                        raise
                    except Exception:
                        pass
                    raise RuntimeError(f"Ollama API error (both /api/chat and /api/generate failed): {str(fallback_error)}")
            raise RuntimeError(f"Ollama API error: {str(e)}")
        except requests.exceptions.ConnectionError:
            raise RuntimeError(
                f"Cannot connect to Ollama at {self.base_url}. "
                f"Make sure Ollama is running: ollama serve"
            )
        except requests.exceptions.Timeout:
            raise RuntimeError(
                f"Ollama request timed out. The model '{self.model}' may be loading. "
                f"Try again in a few seconds, or check if Ollama is running: ollama serve"
            )
        except requests.exceptions.RequestException as e:
            raise RuntimeError(f"Ollama API error: {str(e)}")
    
    def _chat_fallback(self, messages: list[Dict[str, str]], temperature: float, max_tokens: int) -> str:
        """Fallback to /api/generate for older Ollama versions"""
        # Convert messages to a single prompt
        prompt_parts = []
        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            if role == "system":
                prompt_parts.append(f"System: {content}")
            elif role == "user":
                prompt_parts.append(f"User: {content}")
            elif role == "assistant":
                prompt_parts.append(f"Assistant: {content}")
        
        prompt = "\n".join(prompt_parts) + "\nAssistant:"
        
        return self.generate(
            prompt=prompt,
            temperature=temperature,
            max_tokens=max_tokens
        )