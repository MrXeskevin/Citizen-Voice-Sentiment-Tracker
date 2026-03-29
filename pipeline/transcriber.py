"""
Transcriber and Translator Module

This module connects to the Sunbird AI Speech-to-Text (STT) and Translation APIs.
Because it will operate in areas with potentially unreliable rural internet, 
it uses an "exponential back-off" retry pattern. This means if a request times out, 
it will wait 1 second, then 2 seconds, then 4 seconds before trying again, giving 
the network a chance to recover rather than immediately failing.
"""

import os
from dotenv import load_dotenv
load_dotenv()           # Used to read our .env file values safely
import time         # Used to force the program to 'sleep' (wait) between retries
import logging      # Used to track the health of our requests
import requests     # The library used to send HTTP packets to the Sunbird AI servers
from requests.exceptions import Timeout, RequestException

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------
# Load API Credentials securely
# ---------------------------------------------------------
# os.getenv asks the computer's environment (loaded from .env) for these variables.
SUNBIRD_API_KEY = os.getenv("SUNBIRD_API_KEY")
SUNBIRD_STT_ENDPOINT = os.getenv("SUNBIRD_STT_ENDPOINT")
SUNBIRD_TRANSLATE_ENDPOINT = os.getenv("SUNBIRD_TRANSLATE_ENDPOINT")

# If the user forgot to add these to the .env file, we want the system to crash
# intentionally and immediately with a clear error so they can fix it.
if not SUNBIRD_API_KEY or not SUNBIRD_STT_ENDPOINT or not SUNBIRD_TRANSLATE_ENDPOINT:
    raise ValueError(
        "CRITICAL ERROR: Missing Sunbird AI credentials in .env file. "
        "Please ensure SUNBIRD_API_KEY, SUNBIRD_STT_ENDPOINT, and SUNBIRD_TRANSLATE_ENDPOINT are set."
    )

def transcribe_audio(audio_path: str, language: str = 'lug') -> str:
    """
    Sends processed audio file to Sunbird's STT API and returns the Local language text.
    Implements a resilient 3-try loop in case of bad connection.
    
    Args:
        audio_path (str): The location of the processed .wav file.
        language (str): The code for the local language (default 'lug' for Luganda).
        
    Returns:
        str: The raw transcribed text, or an empty string if it fails to find text.
    """
    
    # We will try a maximum of 3 times.
    max_attempts = 3
    
    # Extract the filename from the end of the full path (e.g. "8a3b8...wav")
    filename = os.path.basename(audio_path)

    for attempt in range(max_attempts):
        try:
            # We open the file in 'rb' (read binary) because audio is sent as raw bytes
            with open(audio_path, 'rb') as audio_file:
                # Build the request according to Sunbird AI's API spec
                headers = {'Authorization': f'Bearer {SUNBIRD_API_KEY}'}
                # The 'files' dict uses a tuple to define: (filename, file_content, mime_type)
                files = {'audio': (filename, audio_file, 'audio/wav')}
                data = {'language': language}

                # We give the server 30 seconds to respond before giving up and causing a Timeout
                response = requests.post(
                    SUNBIRD_STT_ENDPOINT, 
                    headers=headers, 
                    files=files, 
                    data=data, 
                    timeout=30
                )

                # Raise an exception automatically if the server responded with an error code (like 401 Unauthorized or 500 Server Error)
                response.raise_for_status()

                # Parse the JSON response back into a Python dictionary
                response_json = response.json()
                
                # APIs sometimes change their keys (e.g. from v1 to v2).
                # We check for both 'audio_transcription' and 'transcript' to be safe.
                # If neither exist, .get() returns an empty string instead of crashing.
                transcript = response_json.get('audio_transcription', response_json.get('transcript', ''))
                
                # If we get here, it succeeded! Return the text and exit the loop.
                return transcript

        except Timeout as e:
            # If the network was too slow:
            if attempt < max_attempts - 1:
                # Exponential back-off math: 2 ^ attempt (where attempt is 0, 1, 2)
                # This results in wait times of: 2^0=1s, 2^1=2s, 2^2=4s.
                wait_time = 2 ** attempt
                logger.warning(f"Connection timeout during transcription. Retrying in {wait_time}s...")
                time.sleep(wait_time)
            else:
                # We have failed 3 times. We must raise the error so the app can show it to the user.
                raise Exception(f"Transcription failed after 3 attempts due to final timeout: {e}")
                
        except RequestException as e:
            # If there is another type of connection error (DNS failure, Connection Reset, etc.):
            if attempt < max_attempts - 1:
                wait_time = 2 ** attempt
                logger.warning(f"Network error during transcription: {e}. Retrying in {wait_time}s...")
                time.sleep(wait_time)
            else:
                raise Exception(f"Transcription failed after 3 attempts due to connection error: {e}")

    # Fallback return (though the code should mathematically never reach here without returning or raising)
    return ""

def translate_to_english(text: str, source_language: str) -> str:
    """
    Sends local text to Sunbird's translation API and translates it to English.
    Required because our LLM Sentiment Analyser performs much better in English.
    
    Args:
        text (str): The raw text to translate.
        source_language (str): The code of the input language (like 'lug' or 'nyn').
        
    Returns:
        str: English text if successful, or the original unaltered text if the translation completely fails (graceful degradation).
    """
    max_attempts = 3

    for attempt in range(max_attempts):
        try:
            # Preparation for Sunbird Translation POST request
            headers = {
                'Authorization': f'Bearer {SUNBIRD_API_KEY}',
                'Content-Type': 'application/json' # Telling the server we are sending JSON data
            }
            # The body of our request
            payload = {
                'text': text,
                'source_language': source_language,
                'target_language': 'en'
            }

            response = requests.post(
                SUNBIRD_TRANSLATE_ENDPOINT,
                headers=headers,
                json=payload, # requests.post will automatically turn this dict into a JSON string
                timeout=30
            )

            # Check for server-side errors
            response.raise_for_status()

            # The translation API returns a dictionary, usually containing a 'text' or 'translation' key.
            response_json = response.json()
            # Try to grab the translation, defaulting back to the original text if it's missing from the return packet
            translated_text = response_json.get('text', response_json.get('translated_text', text))
            
            return translated_text

        except Timeout as e:
            if attempt < max_attempts - 1:
                wait_time = 2 ** attempt
                logger.warning(f"Connection timeout during translation. Retrying in {wait_time}s...")
                time.sleep(wait_time)
            else:
                # Notice here we DO NOT raise an exception. 
                # If translation fails after 3 tries, we simply return the original local text
                # rather than crashing the whole system. This is called "failing gracefully."
                logger.error("Translation completely timed out. Returning original text.")
                return text
                
        except RequestException as e:
            if attempt < max_attempts - 1:
                wait_time = 2 ** attempt
                logger.warning(f"Network error during translation: {e}. Retrying in {wait_time}s...")
                time.sleep(wait_time)
            else:
                logger.error(f"Translation strictly failed. Returning original text. Error: {e}")
                return text

    return text

def get_supported_languages() -> dict:
    """
    Returns a dictionary mapping the human-readable language names to the short codes 
    that Sunbird AI's API expects. This feeds the dropdown menu in the Streamlit UI.
    
    Returns:
        dict: Human-readable names mapped to API codes.
    """
    return {
        'Luganda': 'lug',
        'Runyankole': 'nyn',
        'Acholi (Luo)': 'ach',
        'Ateso': 'teo',
        'Lugbara': 'lgg',
        'Lusoga': 'xog',
        'English': 'en'
    }
