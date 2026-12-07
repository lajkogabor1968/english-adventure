"""Generate the authored study lines only (British Emma, Kokoro, no API key)."""
from pathlib import Path
import hashlib, io, json, os, re, subprocess
import numpy as np
import soundfile as sf
from kokoro import KPipeline
import torch

root = Path(__file__).resolve().parents[1]
html = (root / "index.html").read_text(encoding="utf-8")
hit = re.search(r"^const detectivePronunciation=(\{[^\n]+\});$", html, re.MULTILINE)
if not hit:
    raise RuntimeError("Missing study pronunciation data")
texts = list(json.loads(hit[1]))
if len(texts) != 28 or any(len(text) > 160 or not text.strip() for text in texts):
    raise RuntimeError("Expected exactly 28 approved English study lines")
target = root / "audio" / "detective-v1"
target.mkdir(parents=True, exist_ok=True)
entries = {}
pipeline = None
torch.set_num_threads(2)
for text in texts:
    digest = hashlib.sha256(("kokoro-82m-v1|bf_emma|0.9|" + text).encode()).hexdigest()[:16]
    path = target / (digest + ".mp3")
    entries[text] = "audio/detective-v1/" + path.name
    if not path.exists() or path.stat().st_size < 1000:
        if pipeline is None:
            pipeline = KPipeline(lang_code="b", repo_id="hexgrad/Kokoro-82M", device="cpu")
        spoken = text.replace("1:15 p.m.", "one fifteen P M").replace("3 p.m.", "three P M").replace("2–3", "two to three")
        chunks = [np.asarray(audio, dtype=np.float32) for _, _, audio in pipeline(spoken, voice="bf_emma", speed=0.9) if audio is not None]
        if not chunks:
            raise RuntimeError("Empty speech: " + text)
        pcm = np.concatenate([x for chunk in chunks for x in (chunk, np.zeros(2400, dtype=np.float32))])
        wave = io.BytesIO()
        sf.write(wave, pcm, 24000, format="WAV")
        tmp = path.with_suffix(".tmp.mp3")
        subprocess.run(["ffmpeg","-nostdin","-hide_banner","-loglevel","error","-y","-i","pipe:0","-c:a","libmp3lame","-b:a","64k",str(tmp)],input=wave.getvalue(),check=True)
        if tmp.stat().st_size < 1000:
            raise RuntimeError("Generated MP3 is too short: " + text)
        os.replace(tmp, path)
    subprocess.run(["ffmpeg","-nostdin","-v","error","-xerror","-i",str(path),"-f","null","-"],check=True)
    print(path.name,flush=True)
(target / "manifest.js").write_text("window.DETECTIVE_STUDY_AUDIO = " + json.dumps(entries,ensure_ascii=False,indent=2) + ";\n",encoding="utf-8")
print("28 English study recordings verified",flush=True)
