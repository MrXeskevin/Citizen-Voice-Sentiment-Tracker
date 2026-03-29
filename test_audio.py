import os
import requests
from pipeline.audio_processor import preprocess_audio

def run_test():
    # 1. Download a short sample WAV file from a public URL
    url = "https://raw.githubusercontent.com/mdn/webaudio-examples/master/audio-basics/outfoxing.mp3"
    output_dir = "audio_temp"
    test_input_path = os.path.join(output_dir, "test_input.wav")

    # Ensure the directory exists
    os.makedirs(output_dir, exist_ok=True)

    print(f"Downloading sample audio from {url}...")
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        
        # 2. Save it to audio_temp/test_input.wav
        with open(test_input_path, "wb") as f:
            f.write(response.content)
        print(f"Successfully saved to {test_input_path}")
    except Exception as e:
        print(f"Failed to download audio file: {e}")
        return

    # 3. Call preprocess_audio() on it
    print("\nRunning preprocess_audio()...")
    try:
        result_dict = preprocess_audio(test_input_path, output_dir)
        
        # 4. Prints the returned dict
        print("\nReturned Dictionary:")
        print(result_dict)
        
        # 5. Asserts
        out_path = result_dict.get('output_path', '')
        duration = result_dict.get('duration_ms', 0)
        a_hash = result_dict.get('audio_hash', '')
        
        assert os.path.exists(out_path), f"Assertion failed: Output path {out_path} does not exist."
        assert 2000 <= duration <= 120000, f"Assertion failed: Duration {duration}ms is not within 2000-120000ms range."
        assert len(a_hash) == 64, f"Assertion failed: Hash length is {len(a_hash)}, expected 64."
        
        print("\n✅ All assertions passed successfully! The audio processor is working as expected.")
        
    except Exception as e:
        print(f"\n❌ Test failed: {e}")

if __name__ == "__main__":
    run_test()
