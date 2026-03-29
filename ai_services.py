from pydantic import BaseModel, Field, ValidationError
from tenacity import retry, wait_exponential, stop_after_attempt
import hashlib
import time
import os
import requests
import json
from dotenv import load_dotenv

# Keys will be fetched dynamically inside the functions with override=True to bypass Streamlit cache
STT_URL = "https://api.sunbird.ai/tasks/stt"
LLM_URL = "https://api.sunbird.ai/tasks/sunflower_inference" 

# --- Phase 3: Pydantic Schema Definition ---
class FeedbackExtraction(BaseModel):
    english_translation: str = Field(description="Formal English translation of the feedback.")
    sentiment_score: float = Field(ge=-1.0, le=1.0, description="Sentiment from -1.0 (Very Negative) to 1.0 (Very Positive).")
    category: str = Field(description="One of: [Health, Water, Roads, Education, Security, Agriculture, Other]")
    urgency: str = Field(description="One of: [Low, Medium, High]")
    key_entities: list[str] = Field(description="List of specific locations, names, or organizations mentioned.")

# --- Rate Limiting State ---
last_api_call_time = 0
API_RATE_LIMIT_DELAY = 1.0 # 1 second delay between API calls

def rate_limiter():
    global last_api_call_time
    now = time.time()
    elapsed = now - last_api_call_time
    if elapsed < API_RATE_LIMIT_DELAY:
        time.sleep(API_RATE_LIMIT_DELAY - elapsed)
    last_api_call_time = time.time()

# --- Phase 4: Privacy Constraints Cleanup ---
def cleanup_old_audio():
    """Deletes audio files older than 72 hours to comply with data privacy policies."""
    temp_dir = "temp_audio"
    if not os.path.exists(temp_dir):
        return
        
    now = time.time()
    for filename in os.listdir(temp_dir):
        filepath = os.path.join(temp_dir, filename)
        if os.path.isfile(filepath):
            file_age_hours = (now - os.path.getmtime(filepath)) / 3600
            if file_age_hours > 72:
                try:
                    os.remove(filepath)
                except Exception as e:
                    print(f"Failed to delete old audio {filepath}: {e}")

# --- Phase 1: Robust Audio Pipeline ---
def process_audio(audio_bytes):
    """
    Saves audio, returns path & SHA-256 hash. 
    (Normalization and silence trimming bypassed due to system constraints).
    """
    temp_dir = "temp_audio"
    os.makedirs(temp_dir, exist_ok=True)
    
    # Calculate SHA-256 Hash for privacy-centric record decoupled from file
    file_content = audio_bytes.getbuffer()
    audio_hash = hashlib.sha256(file_content).hexdigest()
    
    output_path = os.path.join(temp_dir, f"proc_{audio_hash[:16]}.wav")
    
    try:
        # Save raw audio directly without heavy FFmpeg processing
        with open(output_path, "wb") as f:
            f.write(file_content)
        
        return {"path": output_path, "hash": audio_hash}
        
    except Exception as e:
        return {"error": f"Audio processing pipeline failed: {e}"}


# --- Phase 2: Resilience & API Calls ---

@retry(wait=wait_exponential(multiplier=1, min=2, max=10), stop=stop_after_attempt(3))
def transcribe_audio(file_path):
    """Calls Sunbird STT with exponential back-off and rate-limiting."""
    env_path = os.path.join(os.path.dirname(__file__), ".env")
    load_dotenv(env_path, override=True)
    current_key = os.getenv("SUNBIRD_STT_API_KEY", "")
    
    if not current_key or "your_" in str(current_key):
        print("Using Mock STT (No valid API key found)")
        time.sleep(2.0)
        return {"text": "We have had absolutely no clean water in Kawempe for three days straight. Please help us."}
        
    rate_limiter()
    headers = {"Authorization": f"Bearer {current_key}"}
    
    with open(file_path, "rb") as f:
        files = {"audio": (os.path.basename(file_path), f, "audio/wav")}
        response = requests.post(STT_URL, headers=headers, files=files)
        response.raise_for_status() 
        
        data = response.json()
        return {"text": data.get("audio_transcription", data.get("text", ""))}


@retry(wait=wait_exponential(multiplier=1, min=2, max=10), stop=stop_after_attempt(3))
def analyze_feedback(text):
    """Calls Sunflower LLM with strict JSON prompt, validated by Pydantic."""
    env_path = os.path.join(os.path.dirname(__file__), ".env")
    load_dotenv(env_path, override=True)
    current_key = os.getenv("SUNFLOWER_LLM_API_KEY", "")
    
    if not current_key or "your_" in str(current_key):
        print("Using Mock Sunflower LLM (No valid API key found)")
        time.sleep(1.5)
        return {
          "english_translation": "We have had absolutely no clean water in Kawempe for three days straight. Please help us.",
          "sentiment_score": -0.85,
          "category": "Water",
          "urgency": "High",
          "key_entities": ["Kawempe", "National Water"]
        }
        
    rate_limiter()
        
    prompt = f"""Analyze this citizen's feedback. 
1. Translate to formal English. 
2. Rate sentiment from -1.0 to 1.0. 
3. Categorize into [Health, Water, Roads, Education, Security, Agriculture, Other]. 
4. Assign Urgency [Low, Medium, High]. 
5. Extract `key_entities` (places, organizations).

Return EXACTLY a JSON matching this schema, nothing else:
{{
  "english_translation": "string",
  "sentiment_score": float,
  "category": "string",
  "urgency": "string",
  "key_entities": ["string"]
}}

Feedback: "{text}"
"""

    headers = {"Authorization": f"Bearer {current_key}", "Content-Type": "application/json"}
    payload = {
        "messages": [
            {"role": "system", "content": "You are a rigid data extractor returning ONLY pure JSON without markdown wrappers."},
            {"role": "user", "content": prompt}
        ],
        "model_type": "qwen"
    }
    
    response = requests.post(LLM_URL, headers=headers, json=payload)
    response.raise_for_status()
    data = response.json()
    
    # Extract Sunbird format
    response_text = data.get("content", data.get("text", ""))
        
    response_text = response_text.replace('```json', '').replace('```', '').strip()
    
    # Pydantic Enforcement
    try:
        parsed = FeedbackExtraction.model_validate_json(response_text)
        return parsed.model_dump()
    except ValidationError as e:
        return {"error": f"LLM returned malformed schema: {e}", "raw": response_text}

@retry(wait=wait_exponential(multiplier=1, min=2, max=10), stop=stop_after_attempt(3))
def generate_policy_brief(reports_df):
    """Generates an executive summary (Resilient via Tenacity)."""
    env_path = os.path.join(os.path.dirname(__file__), ".env")
    load_dotenv(env_path, override=True)
    current_key = os.getenv("SUNFLOWER_LLM_API_KEY", "")
    if not current_key:
        return "Sunflower LLM API Key not found."
        
    rate_limiter()
        
    if reports_df.empty:
        return "No high urgency reports available to summarize."
        
    reports_text = "\n".join([f"- [{row['category']}] {row['english_translation']}" for _, row in reports_df.iterrows()])
    prompt = f"Based on these recent High Urgency reports, write a 200-word Executive Summary.\n\nReports:\n{reports_text}"
    
    headers = {"Authorization": f"Bearer {current_key}", "Content-Type": "application/json"}
    payload = {
        "messages": [{"role": "user", "content": prompt}],
        "model_type": "qwen"
    }
    
    response = requests.post(LLM_URL, headers=headers, json=payload)
    response.raise_for_status()
    
    data = response.json()
    return data.get("content", data.get("text", "No content returned."))
