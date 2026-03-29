"""
Sunflower LLM Sentiment Analyser Module

This module takes the English transcript and sends it to Sunbird's Sunflower LLM.
It uses Pydantic to ensure the LLM strictly returns a correctly formatted JSON object.

Prompt Engineering Rationale:
We explicitly separate `sentiment_score` from `urgency`. This is a critical design 
decision. Someone complaining about a minor issue (e.g. "The clinic floor was dirty")
might have a highly negative sentiment (-0.9), but it is a Low urgency issue. 
Conversely, someone asking calmly for an ambulance ("My wife is in labor, please help")
might have a neutral sentiment (0.0), but requires High urgency. Decoupling these
two concepts creates a more accurate and useful policy dashboard.
"""

import os
from dotenv import load_dotenv
load_dotenv()            # Used to get environment variables securely
import re            # Used for Regular Expressions (finding/cleaning patterns in text)
import json          # Used to parse strings into Python dicts
import logging       # Used to record what is happening in the code
import requests      # Used to communicate over the internet with the LLM API

# Pydantic is a powerful library for data validation. 
# We use it to mathematically force the LLM's response into the exact shape we need.
from pydantic import BaseModel, ValidationError, field_validator
from typing import List

# Setup Logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Load our sensitive credentials from the environment
SUNFLOWER_ENDPOINT = os.getenv("SUNFLOWER_ENDPOINT")
SUNBIRD_API_KEY = os.getenv("SUNBIRD_API_KEY")

if not SUNBIRD_API_KEY or not SUNFLOWER_ENDPOINT:
    raise ValueError("Missing SUNFLOWER_ENDPOINT or SUNBIRD_API_KEY environment variables.")

# ---------------------------------------------------------
# Define our Expected Data Structure using Pydantic
# ---------------------------------------------------------
class FeedbackAnalysis(BaseModel):
    """
    This defines the exact shape of the data we expect the AI to return.
    If the AI returns something like urgency='Critical' (instead of High), 
    Pydantic will instantly throw an error.
    """
    sentiment_score: float
    category: str
    urgency: str
    summary: str
    key_entities: List[str]

    # @field_validator is a special decorator. It runs this function automatically 
    # whenever a FeedbackAnalysis object is created to double-check the values.
    @field_validator('sentiment_score')
    @classmethod
    def validate_sentiment(cls, v: float) -> float:
        # Prevent the AI from giving strange numbers like -5.0 or 1.5
        if not (-1.0 <= v <= 1.0):
            raise ValueError("Sentiment score must be between -1.0 and 1.0")
        return v

    @field_validator('category')
    @classmethod
    def validate_category(cls, v: str) -> str:
        # Force the AI to pick from this specific list
        allowed = ['Health', 'Water', 'Education', 'Security', 'Infrastructure', 'Other']
        if v not in allowed:
            raise ValueError(f"Category must be one of {allowed}")
        return v

    @field_validator('urgency')
    @classmethod
    def validate_urgency(cls, v: str) -> str:
        # Force the AI to pick from this specific list
        allowed = ['Low', 'Medium', 'High']
        if v not in allowed:
            raise ValueError(f"Urgency must be one of {allowed}")
        return v

# ---------------------------------------------------------
# The Prompt that controls the LLM's brain
# ---------------------------------------------------------
SYSTEM_PROMPT = """You are a policy analysis assistant for the Ugandan government.
Analyse the following citizen feedback and extract structured information.
Return ONLY a valid JSON object with these exact fields:
- sentiment_score: a float from -1.0 (very negative) to 1.0 (very positive)
- category: exactly one of [Health, Water, Education, Security, Infrastructure, Other]
- urgency: exactly one of [Low, Medium, High]. Note: urgency is NOT just sentiment.
  A bribery complaint or medical emergency is High even at moderate negative sentiment.
  A complaint about a dirty floor is Low even at high negative sentiment.
- summary: one concise English sentence describing the core complaint
- key_entities: a JSON list of named places, institutions, or objects mentioned
No preamble. No explanation. Return only the JSON object."""


def analyse_feedback(english_transcript: str) -> dict:
    """
    Sends the transcript to the LLM, asks it to fill out our Pydantic model,
    and handles retries if the LLM makes a mistake.
    
    Args:
        english_transcript (str): The translated text of the user's voice note.
        
    Returns:
        dict: The analyzed data guaranteed to match the database requirements.
    """
    
    # If the transcription totally failed, return a default safe dictionary
    if not english_transcript.strip():
        logger.warning("Empty transcript received. Returning default analysis.")
        return {
            'sentiment_score': 0.0, 
            'category': 'Other', 
            'urgency': 'Low',
            'summary': 'Empty or unintelligible audio.', 
            'key_entities': []
        }

    # Setup the HTTP connection instructions
    headers = {
        'Authorization': f'Bearer {SUNBIRD_API_KEY}',
        'Content-Type': 'application/json'
    }

    # Format the message packet exactly how LLMs expect it (System message first, User next)
    payload = {
        'messages': [
            {'role': 'system', 'content': SYSTEM_PROMPT},
            {'role': 'user', 'content': english_transcript}
        ],
        'model_type': 'qwen'
    }

    # A helper function nested inside so we don't have to write the request logic twice
    def _call_llm_api(request_payload: dict) -> str:
        response = requests.post(
            SUNFLOWER_ENDPOINT,
            headers=headers,
            json=request_payload,
            timeout=45  # LLMs take time to "think", so we give it 45 seconds
        )
        response.raise_for_status()
        res_data = response.json()
        
        # We need to dig into the response dictionary to extract just the text 
        # (usually found inside a 'content' key or deep in 'choices[0].message.content')
        if 'content' in res_data:
            return res_data['content']
        elif 'choices' in res_data and len(res_data['choices']) > 0:
            return res_data['choices'][0]['message']['content']
        else:
            raise KeyError(f"Unexpected API response structure: {res_data}")

    try:
        # Attempt 1: Call the LLM with the standard prompt
        raw_llm_text = _call_llm_api(payload)
    except Exception as e:
        logger.error(f"Failed to communicate with LLM: {e}")
        return default_dict("API Communication Failed.")

    # ---------------------------------------------------------
    # Parsing the LLM Output
    # ---------------------------------------------------------
    def parse_and_validate(text: str) -> dict:
        """Helper function to clean up the LLM text and push it through Pydantic."""
        # Sometimes LLMs wrap JSON in markdown (e.g. ```json { ... } ```).
        # We use strict replacing to remove those markdown fences.
        text = text.strip()
        if text.startswith("```json"):
            text = text[7:]
        if text.startswith("```"):
            text = text[3:]
        if text.endswith("```"):
            text = text[:-3]
        text = text.strip()

        # Try to turn the text string into a Python dict
        try:
            parsed_json = json.loads(text)
        except json.JSONDecodeError as e:
            raise ValueError(f"LLM did not return valid JSON. Text was: {text}")

        # Push the dict into our Pydantic model. 
        # If it fails validation (e.g. bad category), it raises a ValidationError!
        valid_model = FeedbackAnalysis(**parsed_json)
        
        # If we got this far, it is perfect. Return it as a dict.
        return valid_model.model_dump()

    # Try our first attempt
    try:
        return parse_and_validate(raw_llm_text)
        
    except ValidationError as e:
        # If Pydantic caught a rule violation (e.g. category="Police" instead of "Security"),
        # we will do something very clever: Reprompt the LLM and ask it to fix its own mistake!
        logger.warning(f"Validation failed on first attempt. Reprompting LLM to fix errors: {e}")
        
        correction_prompt = (
            f"You previously returned an invalid JSON object. Please rewrite it "
            f"so it strictly follows the rules. The errors were: \n{e}\n"
            f"Remember, Category MUST be one of [Health, Water, Education, Security, Infrastructure, Other]. "
            f"Urgency MUST be one of [Low, Medium, High]."
        )
        
        # Append the history so the LLM remembers what it did wrong
        payload['messages'].append({'role': 'assistant', 'content': raw_llm_text})
        payload['messages'].append({'role': 'user', 'content': correction_prompt})

        try:
            # Call API again with corrective instructions
            corrected_text = _call_llm_api(payload)
            # Validate it one last time
            return parse_and_validate(corrected_text)
        except Exception as e2:
            logger.error(f"LLM correction attempt failed completely: {e2}")
            return default_dict("LLM failed logical validation twice.")

    except ValueError as e:
        # This catches the JSONDecode error if the LLM hallucinated totally non-JSON text
        logger.error(e)
        return default_dict("LLM did not return JSON format.")

# Helper function to generate default dict when all else fails
def default_dict(summary_message: str) -> dict:
    return {
        'sentiment_score': 0.0,
        'category': 'Other',
        'urgency': 'Low',
        'summary': summary_message,
        'key_entities': []
    }
