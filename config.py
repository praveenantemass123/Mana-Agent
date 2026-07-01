import os
from typing import Any
import logging
from dotenv import load_dotenv
from google import genai

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("presentation_agent")

# Load environment variables
load_dotenv()

class DeepSeekResponse:
    def __init__(self, text: str):
        self.text = text

class DeepSeekModels:
    def __init__(self, api_key: str):
        self.api_key = api_key

    def generate_content(self, model: str, contents, config=None):
        import requests
        import json
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        # Extract prompt string
        prompt_text = ""
        if isinstance(contents, list):
            prompt_text = "\n".join(str(c) for c in contents)
        else:
            prompt_text = str(contents)
            
        payload = {
            "model": "deepseek-chat",
            "messages": [
                {"role": "user", "content": prompt_text}
            ],
            "temperature": getattr(config, "temperature", 0.2) if config else 0.2
        }
        
        if config:
            mime_type = getattr(config, "response_mime_type", None)
            if mime_type == "application/json":
                payload["response_format"] = {"type": "json_object"}
                
                schema = getattr(config, "response_schema", None)
                if schema:
                    try:
                        schema_dict = schema.model_json_schema()
                    except AttributeError:
                        schema_dict = schema.schema()
                    payload["messages"].insert(0, {
                        "role": "system",
                        "content": f"You are a structured JSON helper. You must respond with a JSON object that strictly adheres to the following JSON schema:\n{json.dumps(schema_dict)}"
                    })
                    
        resp = requests.post("https://api.deepseek.com/chat/completions", json=payload, headers=headers, timeout=60)
        resp.raise_for_status()
        res_json = resp.json()
        text_out = res_json["choices"][0]["message"]["content"]
        return DeepSeekResponse(text_out)

class DeepSeekClient:
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.models = DeepSeekModels(api_key)
        self.is_deepseek = True

def get_gemini_client() -> Any:
    """
    Initializes and returns the client.
    Prioritizes DEEPSEEK_API_KEY. If present, returns a DeepSeekClient wrapper.
    Otherwise, initializes standard Gemini Client using GEMINI_API_KEY.
    """
    # 1. Check for DeepSeek key
    deepseek_key = os.getenv("DEEPSEEK_API_KEY")
    if deepseek_key and deepseek_key.strip():
        logger.info("DEEPSEEK_API_KEY detected. Using DeepSeek client wrapper.")
        return DeepSeekClient(deepseek_key.strip())

    # 2. Check for Gemini key
    gemini_key = os.getenv("GEMINI_API_KEY")
    if gemini_key and gemini_key.strip().startswith("sk-"):
        logger.info("DeepSeek format key detected in GEMINI_API_KEY. Using DeepSeek client wrapper.")
        return DeepSeekClient(gemini_key.strip())

    if not gemini_key or not gemini_key.strip():
        logger.warning("No API keys (GEMINI_API_KEY or DEEPSEEK_API_KEY) set in environment.")
        raise ValueError("API Key missing. Please configure GEMINI_API_KEY or DEEPSEEK_API_KEY in your .env file.")
        
    return genai.Client(api_key=gemini_key.strip())

from typing import Any

# Recommended model names
PRIMARY_MODEL = "gemini-2.5-flash"
PRO_MODEL = "gemini-2.5-pro"

import time
import re

def call_gemini_with_retry(client: Any, model: str, contents: Any, config: Any = None, max_retries: int = 6, initial_delay: float = 4.0) -> Any:
    """
    Calls Gemini generate_content with exponential backoff.
    If using DeepSeek, routes to DeepSeek chat completions directly with retries.
    """
    if hasattr(client, "is_deepseek") and client.is_deepseek:
        for attempt in range(max_retries):
            try:
                return client.models.generate_content(model="deepseek-chat", contents=contents, config=config)
            except Exception as e:
                err_str = str(e).lower()
                if any(term in err_str for term in ["429", "503", "500", "504", "unavailable", "experience high demand"]):
                    if attempt == max_retries - 1:
                        logger.error(f"DeepSeek API error. Retried {max_retries} times. Failing.")
                        raise e
                    time.sleep(initial_delay * (attempt + 1))
                else:
                    raise e

    delay = initial_delay
    for attempt in range(max_retries):
        try:
            return client.models.generate_content(model=model, contents=contents, config=config)
        except Exception as e:
            err_str = str(e).lower()
            if any(term in err_str for term in ["429", "resource_exhausted", "quota", "503", "500", "504", "unavailable", "experience high demand"]):
                if attempt == max_retries - 1:
                    logger.error(f"Gemini API error. Retried {max_retries} times. Failing.")
                    raise e
                
                # Check for explicit retry delay in response text (e.g. "please retry in 45s")
                match = re.search(r"retry in ([\d\.]+)s", err_str)
                if match:
                    wait_time = float(match.group(1)) + 2.0
                    logger.warning(f"Gemini API rate limit/transient hit. Explicit wait requested: sleeping for {wait_time}s...")
                    time.sleep(wait_time)
                else:
                    logger.warning(f"Gemini API rate limit/transient hit. Sleeping for {delay}s...")
                    time.sleep(delay)
                    delay *= 2.0
            else:
                raise e
