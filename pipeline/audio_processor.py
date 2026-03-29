"""
Audio Preprocessing Module

This module takes raw audio files (which might be messy, quiet, or in weird formats)
and cleans them up so an AI model can understand them perfectly. 

Privacy rationale: We don't want to store the actual audio of a user's voice 
long-term. Instead, we generate a unique mathematical "fingerprint" (hash) 
of the audio and delete the original file after 72 hours.
"""

# Import built-in Python libraries
import os          # Used for operating system tasks like creating folders and deleting files
import hashlib     # Used to create a cryptographic "hash" (our secure file fingerprint)
import uuid        # Used to generate universally unique identifiers (random, unique filenames)
import logging     # A better way to print messages or warnings than the basic print() function

# Import external libraries we installed via pip
# pydub is the main library we use to chop, change, and measure audio files
from pydub import AudioSegment
from pydub.effects import normalize
from pydub.silence import detect_nonsilent

# Setup a logger for this file. It lets us print warning messages if something goes wrong.
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def preprocess_audio(input_path: str, output_dir: str) -> dict:
    """
    Process an audio file (any common format) and standardize it for the Sunbird STT API.
    
    Args:
        input_path (str): Where the raw audio file currently lives.
        output_dir (str): The folder where we want to save our clean, processed WAV file.
        
    Returns:
        dict: A dictionary containing the new file's path, its length (duration), and its secure hash.
    """
    
    # ---------------------------------------------------------
    # Step 1: Create a secure fingerprint (hash) of the file
    # ---------------------------------------------------------
    # We open the file in 'rb' (read-binary) mode so we are looking at the raw 1s and 0s.
    with open(input_path, 'rb') as f:
        original_bytes = f.read()
        
    # SHA-256 is an algorithm that scrambles the data into a fixed-length string of characters.
    # If even one second of the audio is different, this hash will change completely!
    audio_hash = hashlib.sha256(original_bytes).hexdigest()

    # ---------------------------------------------------------
    # Step 2: Load the audio
    # ---------------------------------------------------------
    # AudioSegment is smart enough to handle MP3, WAV, OGG, etc., automatically.
    audio = AudioSegment.from_file(input_path)

    # ---------------------------------------------------------
    # Step 3: Standardize the audio format for the AI
    # ---------------------------------------------------------
    # Set to Mono (1 channel, left/right combined). AI models don't need stereo sound.
    audio = audio.set_channels(1)
    
    # Set frame rate to 16,000 Hertz (16kHz). This is standard for speech recognition 
    # because human speech primarily falls into this frequency band.
    audio = audio.set_frame_rate(16000)

    # ---------------------------------------------------------
    # Step 4: Normalize (Volume adjustment)
    # ---------------------------------------------------------
    # If the person whispered or held their phone far away, normalize() boosts the volume 
    # evenly without distorting it. This ensures the AI can actually hear what was said.
    audio = normalize(audio)

    # ---------------------------------------------------------
    # Step 5: Trim leading and trailing silence
    # ---------------------------------------------------------
    # Sometimes people hit 'record' and sit in silence for 5 seconds before talking.
    # detect_nonsilent finds all the chunks where volume is above -40 dBFS (decibels relative to full scale)
    # and longer than half a second (500 ms).
    nonsilent_ranges = detect_nonsilent(audio, min_silence_len=500, silence_thresh=-40)
    
    if nonsilent_ranges:
        # non_silent_ranges is a list of lists, like: [ [start_time, end_time], [start, end] ]
        # We grab the very first start_time [0][0] and the very last end_time [-1][1]
        start_trim = nonsilent_ranges[0][0]
        end_trim = nonsilent_ranges[-1][1]
        
        # We slice the audio just like we would slice a Python list
        audio = audio[start_trim:end_trim]

    # Find out the total duration in milliseconds
    duration_ms = len(audio)

    # ---------------------------------------------------------
    # Step 6: Validate audio length
    # ---------------------------------------------------------
    # We enforce a rule: Voice notes must be between 2 seconds (2000ms) and 2 minutes (120000ms).
    if not (2000 <= duration_ms <= 120000):
        raise ValueError(f"Audio duration ({duration_ms} ms) is outside the acceptable range of 2000ms to 120000ms.")

    # ---------------------------------------------------------
    # Step 7: Export the cleaned file
    # ---------------------------------------------------------
    # os.makedirs creates the folder if it doesn't exist yet. exist_ok=True means "don't crash if it's already there".
    os.makedirs(output_dir, exist_ok=True)

    # uuid4() generates a random string characters (like "5a1b3c2..."). 
    # This guarantees we NEVER accidentally overwrite another user's file.
    unique_filename = f"{uuid.uuid4().hex}.wav"
    output_path = os.path.join(output_dir, unique_filename)
    
    # Finally, save the modified audio object back to the hard drive as a standard .wav file
    audio.export(output_path, format="wav")

    # Return the dictionary of data to the function that called us.
    return {
        'output_path': output_path,
        'duration_ms': duration_ms,
        'audio_hash': audio_hash
    }


def delete_audio_file(file_path: str) -> None:
    """
    Safely deletes a file from disk. Will not crash if the file is already gone.
    To be called 72 hours after storage to uphold privacy commitments.
    
    Args:
        file_path (str): Path to the file that should be deleted.
    """
    # A try/except block is used for "dangerous" operations.
    # We 'try' to do it, but if it fails (because the file doesn't exist or is locked),
    # the program jumps to 'except' instead of crashing completely.
    try:
        # Check if the file actually exists on the hard drive
        if os.path.exists(file_path):
            os.remove(file_path)  # Delete it
            logger.info(f"Successfully deleted audio file: {file_path}")
        else:
            logger.warning(f"Audio file to delete did not exist: {file_path}")
    except Exception as e:
        # If any other error happens (like permission denied), print what the error was.
        logger.warning(f"Could not delete file {file_path}: {e}")
