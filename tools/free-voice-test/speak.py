"""One-off voice test (Mitch, 2026-12-20): speak the sample script's lines (scripts/aff-0000.json) with one free,
commercially usable open-source voice, one wav per scene, then transcribe each with Whisper so wrong words show.
python tools/free-voice-test/speak.py ENGINE OUTDIR   (ENGINE: kokoro-michael, kokoro-george, chatterbox-turbo,
qwen3-ryan, qwen3-aiden, pocket-alba). Nothing here touches the real pipeline or its default voice."""
import json, re, sys, time
from pathlib import Path
import numpy as np, soundfile as sf

engine, out = sys.argv[1], Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
lines = [s["say"] for s in json.loads(Path("scripts/aff-0000.json").read_text())["scenes"]]
t0 = time.time()

if engine.startswith("kokoro"):
    from kokoro import KPipeline
    voice = {"kokoro-michael": ("a", "am_michael"), "kokoro-george": ("b", "bm_george"), "kokoro-fenrir": ("a", "am_fenrir")}[engine]
    pipe = KPipeline(lang_code=voice[0])
    def say(t):
        return np.concatenate([a.numpy() if hasattr(a, "numpy") else a for _, _, a in pipe(t, voice=voice[1], speed=1.0)]), 24000
elif engine == "chatterbox-turbo":
    from chatterbox.tts_turbo import ChatterboxTurboTTS
    m = ChatterboxTurboTTS.from_pretrained(device="cpu")
    def say(t):
        return m.generate(t).squeeze().numpy(), m.sr
elif engine == "chatterbox":
    from chatterbox.tts import ChatterboxTTS
    m = ChatterboxTTS.from_pretrained(device="cpu")
    def say(t):
        return m.generate(t).squeeze().numpy(), m.sr
elif engine.startswith("qwen3"):
    import torch
    from qwen_tts import Qwen3TTSModel
    m = Qwen3TTSModel.from_pretrained("Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice", device_map="cpu", dtype=torch.float32)
    spk = {"qwen3-ryan": "Ryan", "qwen3-aiden": "Aiden"}[engine]
    def say(t):
        w, sr = m.generate_custom_voice(text=t, language="English", speaker=spk,
                                        instruct="Confident, warm male YouTube narrator, natural and conversational, upbeat pace.")
        return np.asarray(w[0]), sr
elif engine.startswith("pocket"):
    from pocket_tts import TTSModel
    m = TTSModel.load_model(); st = m.get_state_for_audio_prompt(engine.split("-", 1)[1])
    def say(t):
        return m.generate_audio(st, t).numpy(), m.sample_rate
else:
    sys.exit(f"unknown engine {engine}")

print(f"{engine}: model ready in {time.time()-t0:.0f}s", flush=True)
for i, t in enumerate(lines):
    t1 = time.time(); a, sr = say(t)
    sf.write(out / f"{engine}-s{i}.wav", a.astype("float32"), sr)
    print(f"  scene {i}: {len(a)/sr:.2f}s audio in {time.time()-t1:.1f}s", flush=True)

from faster_whisper import WhisperModel
wm = WhisperModel("small.en", device="cpu", compute_type="int8")
norm = lambda s: re.sub(r"[^a-z0-9 ]", "", s.lower().replace("-", " ")).split()
report = []
for i, t in enumerate(lines):
    segs, _ = wm.transcribe(str(out / f"{engine}-s{i}.wav"), language="en")
    heard = " ".join(s.text.strip() for s in segs)
    report.append({"scene": i, "said": t, "heard": heard, "match": norm(heard) == norm(t)})
    print(f"  {'OK ' if report[-1]['match'] else 'BAD'} {i}: {heard}", flush=True)
(out / f"{engine}-whisper.json").write_text(json.dumps(report, indent=1))
