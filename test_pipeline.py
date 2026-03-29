import os
import glob
from pipeline.pipeline_runner import run_pipeline
from database.db import get_all_feedback

def main():
    # 1. Identify a WAV file in audio_temp/ to test with
    wav_files = glob.glob('audio_temp/*.wav')
    if not wav_files:
        print("No WAV files found in audio_temp/. Please run test_audio.py first.")
        return
    
    test_file_path = wav_files[0]
    print(f"Testing pipeline with file: {test_file_path}")
    
    # Read the audio file as bytes, mimicking Streamlit's audio input
    with open(test_file_path, 'rb') as f:
        audio_input = f.read()

    # 2. Run run_pipeline()
    print("Running pipeline... (This involves API calls and may take a moment)")
    result = run_pipeline(
        audio_input=audio_input,
        language_code='lug',
        location='Test District'
    )
    
    # 3. Print the full result dict
    print("\n--- Pipeline Result ---")
    import json
    # Use json.dumps for a prettier print if possible, fallback to string if not serializable
    try:
        print(json.dumps(result, indent=2))
    except TypeError:
        print(result)
    
    # 4. If success is True, query the database and print the last saved record
    if result.get('success'):
        print("\n--- Database Check ---")
        print("Pipeline succeeded! Querying the database...")
        all_records = get_all_feedback()
        if all_records:
            # Assuming get_all_feedback returns a chronological list, the last element is the newest
            last_record = all_records[-1]
            print("\nLast Saved Record in Database:")
            try:
                # We format datetime to string to avoid serialization errors during display
                for key, value in last_record.items():
                    print(f"  {key}: {value}")
            except Exception as e:
                print(last_record)
        else:
            print("No records found in the database. Ensure save_feedback() is working properly.")
    else:
        print("\nPipeline was not successful. Review the error message above.")

if __name__ == '__main__':
    main()
