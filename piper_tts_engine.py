import subprocess
import tempfile
import soundfile as sf
import sounddevice as sd

def clean_text(t: str):
    t = t.replace("\n", " ").strip()
    t = t.replace('"', "'")
    return t

def speak_with_piper(text: str, model_path: str, config_path: str):
    text = clean_text(text)

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        wav_path = tmp.name

    cmd = [
        "piper",
        "--model", model_path,
        "--config", config_path,
        "--text", text,
        "--output_file", wav_path,
    ]

    subprocess.run(cmd, check=True)

    # play audio full length
    data, sr = sf.read(wav_path)
    sd.play(data, sr)
    sd.wait()
