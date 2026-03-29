"""
Pipeline Runner Module

This is the central orchestrator (the "brain" or "conductor") of the Citizen Voice Sentiment Tracker (CVST).
It connects all the separate modules we built earlier (Audio Processing, Transcription, Analysis, and Database)
and runs them in a specific sequence.

By separating this orchestration logic from our Streamlit app, we keep our code clean and modular.
If we ever decide to build a mobile app or a Telegram bot, we can just call `run_pipeline()` 
without rewriting any of this logic!
"""

import os
import uuid
import json
import logging

# Import our custom modules from the other files we built
from pipeline.audio_processor import preprocess_audio, delete_audio_file
from pipeline.transcriber import transcribe_audio, translate_to_english
from pipeline.analyser import analyse_feedback
from database.db import save_feedback

# Setup Logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def run_pipeline(audio_input, language_code: str, location: str = '') -> dict:
    """
    Executes the full pipeline for a single citizen feedback submission.
    
    Args:
        audio_input: Bytes or a file-like object containing the raw audio data (from Streamlit).
        language_code (str): The local language of the audio (e.g., 'lug', 'nyn').
        location (str): Optional text indicating the sub-county or district.
        
    Returns:
        dict: A dictionary indicating success/failure and containing the results.
    """
    
    # We wrap the entire process in a general try/except block.
    # This prevents the whole Streamlit application from crashing if an unexpected error occurs.
    try:
        # ---------------------------------------------------------
        # Step 1: Save the raw audio input to a temporary file
        # ---------------------------------------------------------
        # We need a place to store temporary files while manipulating them.
        temp_dir = "audio_temp"
        # Ensure the directory exists. exist_ok=True means it won't crash if it already exists.
        os.makedirs(temp_dir, exist_ok=True)
        
        # Create a universally unique identifier (UUID) for the file name.
        # This prevents two users submitting at the exact same millisecond from overwriting each other's files.
        raw_audio_filename = f"{uuid.uuid4().hex}.wav"
        raw_audio_path = os.path.join(temp_dir, raw_audio_filename)
        
        # Write the audio bytes to the hard drive
        with open(raw_audio_path, 'wb') as f:
            # If from Streamlit's st.audio_input, we might need to read()
            if hasattr(audio_input, 'read'):
                f.write(audio_input.read())
            else:
                f.write(audio_input)
                
        logger.info(f"Step 1 Complete: Audio saved temporarily at {raw_audio_path}")

        # ---------------------------------------------------------
        # Step 2: Clean and Normalize the Audio
        # ---------------------------------------------------------
        # We pass the temporary file to our audio_processor.
        try:
            processed_audio_data = preprocess_audio(raw_audio_path, temp_dir)
            processed_audio_path = processed_audio_data['output_path']
        except ValueError as e:
            # We catch ValueError specifically because our audio_processor raises it 
            # when the duration is strictly outside the 2 to 120 seconds range.
            logger.error(f"Audio preprocessing failed: {e}")
            # Delete the raw file since we're bailing out early
            delete_audio_file(raw_audio_path)
            return {'success': False, 'error': str(e)}

        logger.info("Step 2 Complete: Audio preprocessed successfully.")

        # ---------------------------------------------------------
        # Step 3: Transcribe Local Audio to Text (Speech-to-Text)
        # ---------------------------------------------------------
        local_transcript = transcribe_audio(processed_audio_path, language_code)
        
        if not local_transcript.strip():
            # If the API returned nothing, the audio quality might be too bad or just pure silence.
            # Clean up both the raw and processed files before returning the error.
            delete_audio_file(raw_audio_path)
            delete_audio_file(processed_audio_path)
            return {'success': False, 'error': 'Transcription returned empty. Check audio quality.'}
            
        logger.info("Step 3 Complete: Audio transcribed successfully.")

        # ---------------------------------------------------------
        # Step 4: Translate the Local Text to English
        # ---------------------------------------------------------
        # This uses the graceful degradation we built—if translation fails, it just returns the local text.
        english_transcript = translate_to_english(local_transcript, language_code)
        logger.info("Step 4 Complete: Transcript translated to English.")

        # ---------------------------------------------------------
        # Step 5: AI Sentiment and Entity Analysis
        # ---------------------------------------------------------
        # Pass the English transcript to our LLM for JSON analysis.
        analysis_result = analyse_feedback(english_transcript)
        logger.info("Step 5 Complete: AI Sentiment Analysis generated.")

        # ---------------------------------------------------------
        # Step 6: Build the Complete Record Dictionary
        # ---------------------------------------------------------
        # This matches the schema we promised the `save_feedback` function in `database/db.py`.
        record = {
            'location': location,
            'language_code': language_code,
            'audio_file_hash': processed_audio_data['audio_hash'],
            'transcript_local': local_transcript,
            'transcript_en': english_transcript,
            'sentiment_score': analysis_result['sentiment_score'],
            'category': analysis_result['category'],
            'urgency': analysis_result['urgency'],
            'summary_en': analysis_result['summary'],
            # key_entities must be stored as a JSON string in SQLite, so we use json.dumps()
            'key_entities': json.dumps(analysis_result['key_entities'])
        }
        logger.info("Step 6 Complete: Unified record built.")

        # ---------------------------------------------------------
        # Step 7: Save to Database
        # ---------------------------------------------------------
        save_feedback(record)
        logger.info("Step 7 Complete: Record successfully saved to the database.")

        # ---------------------------------------------------------
        # Step 8: Clean Up Temporary Audio Files
        # ---------------------------------------------------------
        # We delete both the raw file and the processed WAV file to respect citizen privacy 
        # and save disk space. Everything we need is now in the database.
        delete_audio_file(raw_audio_path)
        delete_audio_file(processed_audio_path)
        logger.info("Step 8 Complete: Safe file deletion completed.")

        # ---------------------------------------------------------
        # Step 9: Return Success
        # ---------------------------------------------------------
        return {
            'success': True, 
            'record': record, 
            'summary': analysis_result['summary']
        }

    except Exception as e:
        # A catch-all for any unhandled errors (e.g. out of memory, database locked)
        logger.error(f"Unhandled error in pipeline: {e}")
        return {'success': False, 'error': str(e)}
