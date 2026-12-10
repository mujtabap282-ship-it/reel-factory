# Reel Factory

Makes one vertical short (1080×1920, ~30–45 s) every day for Bill & Rent Rescue, fully automatically:

1. **Script**: the next entry in `scripts/scripts.json` (facts checked against official sources).
2. **AI B-roll**: three cinematic clips from **Wan 2.1 T2V 1.3B** (Apache-2.0), generated on Kaggle's free GPU by `gpu/broll.py`.
3. **Voiceover**: **Piper** TTS on CPU, voice `en_US-libritts_r-medium` (LibriTTS-R dataset, CC BY 4.0).
4. **Render**: `src/render.py` adds headline cards, captions, brand and progress bar with ffmpeg.
5. **Publish**: the MP4 and its caption are attached to a GitHub Release each day.

If the GPU step is unavailable, the video still renders with an animated gradient background.

## Setup (one time)
Repository secrets (Settings → Secrets and variables → Actions):
- `KAGGLE_USERNAME`: your Kaggle username.
- `KAGGLE_API_TOKEN`: the token Kaggle shows under Settings → API → Generate New Token (or `KAGGLE_KEY` from a legacy kaggle.json). A phone-verified account is needed for GPU + internet.

Run it now: Actions → **Daily reel** → Run workflow.

## Run locally
```
pip install piper-tts pillow
python src/render.py itemized-bill --broll broll --voice en_US-libritts_r-medium.onnx
```

## Credits
Voice: Piper (MIT) with a LibriTTS-R voice (CC BY 4.0). Video model: Wan 2.1 (Apache-2.0). Font: Inter (SIL OFL).
Content is general information, not legal or medical advice.
