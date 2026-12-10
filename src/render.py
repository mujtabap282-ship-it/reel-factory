"""Render one vertical short (1080x1920) from scripts/scripts.json.

usage: python src/render.py <script-id> [--broll DIR] [--voice MODEL.onnx] [--out FILE]

- B-roll: MP4s named <script-id>-<n>.mp4 in --broll (made on a GPU by gpu/broll.py).
  Missing clips fall back to an animated gradient, so a video is always produced.
- Voice: Piper TTS (CPU). Without --voice, segments get silent audio of estimated
  length (handy for layout tests)."""
import argparse, json, os, subprocess, sys, tempfile, wave
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, H, FPS = 1080, 1920, 30
BOLD = os.path.join(ROOT, "fonts", "Inter-ExtraBold.otf")
SEMI = os.path.join(ROOT, "fonts", "Inter-SemiBold.otf")
ACCENT = (255, 199, 44)
BRAND = {"deposit": "Deposit Deadline", "medbill": "Medical Bill Rescue", "lemon": "Bill & Rent Rescue"}


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        sys.exit("command failed: " + " ".join(cmd[:6]) + "...\n" + r.stderr[-1500:])


def wrap(draw, text, font, maxw):
    lines, line = [], ""
    for w in text.split():
        t = (line + " " + w).strip()
        if draw.textlength(t, font=font) <= maxw:
            line = t
        else:
            lines.append(line); line = w
    return lines + [line]


def card(seg, idx, total, product, path):
    """Transparent overlay: headline box, subline, brand, progress bar."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    # soft dark gradient at top and bottom for legibility
    for y in range(H):
        a = 0
        if y < 760: a = int(150 * (1 - y / 760))
        if y > 1350: a = int(170 * ((y - 1350) / (H - 1350)))
        if a: d.line([(0, y), (W, y)], fill=(0, 0, 0, a))
    size = 92
    while True:
        f = ImageFont.truetype(BOLD, size)
        lines = wrap(d, seg["show"], f, W - 200)
        if len(lines) <= 3 or size <= 60: break
        size -= 6
    y = 300
    for ln in lines:
        tw = d.textlength(ln, font=f)
        x = (W - tw) / 2
        d.rounded_rectangle([x - 26, y - 14, x + tw + 26, y + size + 18], radius=18, fill=ACCENT + (255,))
        d.text((x, y), ln, font=f, fill=(15, 20, 30))
        y += size + 40
    fs = ImageFont.truetype(SEMI, 52)
    y += 20
    for ln in wrap(d, seg.get("sub", ""), fs, W - 180):
        tw = d.textlength(ln, font=fs)
        d.text(((W - tw) / 2 + 2, y + 2), ln, font=fs, fill=(0, 0, 0, 200))
        d.text(((W - tw) / 2, y), ln, font=fs, fill=(255, 255, 255))
        y += 70
    # bottom caption of the spoken line
    fc = ImageFont.truetype(SEMI, 46)
    cl = wrap(d, seg["say"], fc, W - 160)
    cy = H - 330 - 62 * len(cl)
    for ln in cl:
        tw = d.textlength(ln, font=fc)
        d.text(((W - tw) / 2, cy), ln, font=fc, fill=(235, 240, 248))
        cy += 62
    fb = ImageFont.truetype(BOLD, 40)
    b = BRAND.get(product, "Bill & Rent Rescue")
    d.text(((W - d.textlength(b, font=fb)) / 2, H - 190), b, font=fb, fill=ACCENT)
    fh = ImageFont.truetype(SEMI, 32)
    h = "@billandrentrescue · general info, not legal advice"
    d.text(((W - d.textlength(h, font=fh)) / 2, H - 135), h, font=fh, fill=(210, 215, 225))
    # progress bar
    d.rectangle([0, 0, W, 12], fill=(255, 255, 255, 60))
    d.rectangle([0, 0, int(W * (idx + 1) / total), 12], fill=ACCENT + (255,))
    im.save(path)


def tts(text, voice, path):
    if voice:
        r = subprocess.run([sys.executable, "-m", "piper", "-m", voice, "-f", path, "--length-scale", os.environ.get("VOICE_SPEED", "1.18"), "-s", os.environ.get("VOICE_SPEAKER", "0"), "--sentence-silence", "0.25"], input=text,
                           capture_output=True, text=True)
        if r.returncode == 0 and os.path.exists(path):
            with wave.open(path) as w:
                return w.getnframes() / w.getframerate()
        print("piper failed, using silence:", r.stderr[-300:])
    dur = max(1.8, len(text.split()) / 2.6)
    run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=22050:cl=mono", "-t", f"{dur:.2f}", path])
    return dur


def background(clip, dur, i, out_args):
    vf_common = "eq=brightness=-0.06:saturation=1.08,vignette=PI/5"
    if clip and os.path.exists(clip):
        return (["-stream_loop", "-1", "-i", clip],
                f"[0:v]scale={W+60}:-2,crop={W}:{H}:x='(iw-{W})/2+sin(t/2)*25':y='(ih-{H})/2',fps={FPS},{vf_common},"
                f"setpts=PTS-STARTPTS[bg]")
    c = ["0x0b2140", "0x14305a", "0x1e1b3a", "0x0f2a2e"]
    return (["-f", "lavfi", "-i", f"gradients=s={W}x{H}:c0={c[i%4]}:c1={c[(i+1)%4]}:x0=0:y0=0:x1={W}:y1={H}:speed=0.02:rate={FPS}"],
            f"[0:v]{vf_common}[bg]")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("sid"); ap.add_argument("--broll", default=""); ap.add_argument("--voice", default="")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    script = next(s for s in json.load(open(os.path.join(ROOT, "scripts", "scripts.json"))) if s["id"] == a.sid)
    out = a.out or os.path.join(ROOT, "out", a.sid + ".mp4")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    tmp = tempfile.mkdtemp()
    segs = script["segments"]
    clips = [os.path.join(a.broll, f"{a.sid}-{n}.mp4") for n in range(len(script["broll"]))] if a.broll else []
    parts = []
    for i, seg in enumerate(segs):
        wav, png, mp4 = f"{tmp}/s{i}.wav", f"{tmp}/s{i}.png", f"{tmp}/s{i}.mp4"
        dur = tts(seg["say"], a.voice, wav) + 0.6
        card(seg, i, len(segs), script["product"], png)
        clip = clips[i % len(clips)] if clips else None
        bg_in, bg_f = background(clip, dur, i, None)
        fc = (bg_f + f";[1:v]format=rgba,fade=in:st=0:d=0.25:alpha=1[ov];"
              f"[bg][ov]overlay=0:0:format=auto,format=yuv420p[v];[2:a]apad,aresample=44100[a]")
        run(["ffmpeg", "-y", "-v", "error", *bg_in, "-loop", "1", "-framerate", str(FPS), "-i", png, "-i", wav,
             "-filter_complex", fc, "-map", "[v]", "-map", "[a]", "-t", f"{dur:.2f}",
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-r", str(FPS),
             "-c:a", "aac", "-b:a", "128k", "-ac", "2", mp4])
        parts.append(mp4)
    lst = f"{tmp}/list.txt"
    open(lst, "w").write("".join(f"file '{p}'\n" for p in parts))
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy",
         "-movflags", "+faststart", out])
    open(out.rsplit(".", 1)[0] + ".txt", "w").write(script["caption"] + "\n")
    print(out)


if __name__ == "__main__":
    main()
