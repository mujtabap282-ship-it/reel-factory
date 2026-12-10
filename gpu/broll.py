"""Runs on Kaggle's free GPU (T4 / P100). Generates short cinematic B-roll clips with
Wan 2.1 T2V 1.3B (Apache-2.0) via diffusers. Reads prompts from prompts.json (bundled
next to this file by the GitHub workflow) and writes MP4s to /kaggle/working/broll/."""
import json, os, subprocess, sys, time

subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-U",
                "diffusers>=0.33", "transformers", "accelerate", "ftfy", "imageio[ffmpeg]"], check=True)

import torch
from diffusers import AutoencoderKLWan, WanPipeline
from diffusers.utils import export_to_video

PROMPTS_INLINE = None  # replaced by the GitHub workflow with the day's prompts (JSON list)
prompts = PROMPTS_INLINE if PROMPTS_INLINE else json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "prompts.json")))
OUT = "/kaggle/working/broll"
os.makedirs(OUT, exist_ok=True)

MODEL = "Wan-AI/Wan2.1-T2V-1.3B-Diffusers"
gpu_name = torch.cuda.get_device_name(0) if torch.cuda.is_available() else "cpu"
# T4/P100 only emulate bf16 (falls back to a math attention kernel that needs ~18 GB and crashes), so use native fp16 unless the GPU is Ampere or newer.
bf16 = torch.cuda.is_available() and torch.cuda.get_device_capability(0)[0] >= 8 and torch.cuda.is_bf16_supported()
dtype = torch.bfloat16 if bf16 else torch.float16
print("GPU:", gpu_name, "dtype:", dtype, flush=True)

vae = AutoencoderKLWan.from_pretrained(MODEL, subfolder="vae", torch_dtype=torch.float32)
pipe = WanPipeline.from_pretrained(MODEL, vae=vae, torch_dtype=dtype)
pipe.enable_model_cpu_offload()

NEG = ("low quality, blurry, distorted, deformed hands, extra fingers, text, watermark, logo, subtitles, "
       "cartoon, anime, oversaturated, jpeg artifacts, static, frozen frame")
STYLE = ", photorealistic, cinematic lighting, smooth slow camera motion, high detail"

log = []
for i, p in enumerate(prompts):
    t0 = time.time()
    frames = pipe(prompt=p["prompt"] + STYLE, negative_prompt=NEG,
                  height=832, width=480,          # vertical 9:16-ish, native Wan size
                  num_frames=49,                   # ~3 s at 16 fps
                  guidance_scale=5.0, num_inference_steps=int(os.environ.get("STEPS", "30")),
                  generator=torch.Generator("cpu").manual_seed(1234 + i)).frames[0]
    path = f"{OUT}/{p['name']}.mp4"
    export_to_video(frames, path, fps=16)
    log.append({"name": p["name"], "seconds": round(time.time() - t0, 1)})
    print(log[-1], flush=True)
json.dump({"gpu": gpu_name, "clips": log}, open(f"{OUT}/log.json", "w"), indent=1)
