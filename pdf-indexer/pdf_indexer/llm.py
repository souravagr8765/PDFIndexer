import httpx
import json
from typing import List, Dict, Any
from pdf_indexer.config import get_api_key, get_llm_model
from pdf_indexer.utils import logger

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

def generate_topics(folder_text: str) -> List[Dict[str, Any]]:
    """Calls OpenRouter LLM to summarize folder text into hierarchical topics."""
    logger.info("Generating indexed topics via LLM...")
    
    api_key = get_api_key()
    model = get_llm_model()
    
    prompt = """
    You are an expert librarian and data indexer. Analyze the following extracted text from a folder of PDFs.
    The text is formatted with distinct file and page markers.
    
    Generate a hierarchical table of contents or topics out of this data.
    Return your response strictly as a compressed JSON array of objects. 
    Each object must have:
    - "topic_name": "String name of the broad topic"
    - "key_concepts": ["concept1", "concept2"]
    - "related_pages": {"concept1": ["file1.pdf: pg 5", "file2.pdf: pg 10"]}
    
    Return ONLY a valid JSON array. Be meticulous about syntax.
    
    TEXT:
    """ + folder_text[:80000] # Cap input roughly appropriately for typical context lengths
    
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.1
    }
    
    with httpx.Client(timeout=120.0) as client:
        try:
            response = client.post(OPENROUTER_URL, headers=headers, json=payload)
            response.raise_for_status()
            content = response.json().get("choices", [{}])[0].get("message", {}).get("content", "[]")
            
            content = content.strip()
            if content.startswith("```json"):
                content = content[7:]
            if content.endswith("```"):
                content = content[:-3]
            
            return json.loads(content.strip())
        except Exception as e:
            logger.error(f"LLM generation failed: {e}")
            if hasattr(e, 'response') and e.response:
                logger.error(f"Response: {e.response.text}")
            return []
