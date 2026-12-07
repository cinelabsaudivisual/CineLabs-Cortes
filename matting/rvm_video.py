#!/usr/bin/env python3
"""Recorte de vídeo com RobustVideoMatting. Uso:
  rvm_video.py ENTRADA.mp4 SAIDA.mov [--model mobilenetv3|resnet50] [--ratio 0.5] [--alpha alpha.mp4]
SAIDA.mov = ProRes 4444 com canal alfa real. Roda no Apple GPU (MPS)."""
import argparse, subprocess, sys, json, os
from pathlib import Path
import numpy as np, torch

B = Path(__file__).resolve().parent
sys.path.insert(0, str(B / "RobustVideoMatting"))
from model import MattingNetwork  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("src"); ap.add_argument("out")
ap.add_argument("--model", default="mobilenetv3")
ap.add_argument("--ratio", type=float, default=0.5, help="downsample_ratio (0.25 HD, 0.5 vertical ~600px, 1.0 se <=512px)")
ap.add_argument("--alpha", help="também grava o alfa em escala de cinza")
ap.add_argument("--seq", help="grava sequência PNG RGBA (alfa com níveis) neste diretório, em vez de ProRes")
a = ap.parse_args()

p = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0",
    "-show_entries", "stream=width,height,r_frame_rate", "-of", "json", a.src]))["streams"][0]
w, h, fps = p["width"], p["height"], p["r_frame_rate"]
dev = "mps" if torch.backends.mps.is_available() else "cpu"
net = MattingNetwork(a.model).eval().to(dev)
net.load_state_dict(torch.load(B / "pesos" / f"rvm_{a.model}.pth", map_location=dev))
HALF = dev == "mps" and not os.environ.get("RVM_FP32")   # fp16: ~16 % mais rápido, alfa idêntico (MAE 0,012/255 medido)
if HALF: net = net.half()

rd = subprocess.Popen(["ffmpeg", "-v", "error", "-i", a.src, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
import os
if a.seq:
    os.makedirs(a.seq, exist_ok=True)
    wr = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{w}x{h}", "-r", fps,
        "-i", "-", "-start_number", "1", a.seq + "/p_%06d.png"], stdin=subprocess.PIPE)
else:
    wr = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{w}x{h}", "-r", fps,
        "-i", "-", "-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le", a.out], stdin=subprocess.PIPE)
wa = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{w}x{h}", "-r", fps,
    "-i", "-", "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", a.alpha], stdin=subprocess.PIPE) if a.alpha else None

rec = [None] * 4; n = 0
with torch.no_grad():
    while True:
        buf = rd.stdout.read(w * h * 3)
        if len(buf) < w * h * 3: break
        src = torch.from_numpy(np.frombuffer(buf, np.uint8).reshape(h, w, 3).copy()).to(dev).permute(2, 0, 1)[None].float() / 255
        if HALF: src = src.half()
        if n == 0:                                   # aquecimento: sem memória, os primeiros ~15 quadros saem com buracos no recorte
            for _ in range(15): _, _, *rec = net(src, *rec, a.ratio)
        fgr, pha, *rec = net(src, *rec, a.ratio)
        pa = pha[0, 0].clamp(0, 1)
        if a.seq: pa = ((pa - 0.2) / 0.65).clamp(0, 1)
        al = (pa * 255).byte().cpu().numpy()
        rgba = np.dstack([buf_rgb := np.frombuffer(buf, np.uint8).reshape(h, w, 3), al])
        wr.stdin.write(rgba.tobytes())
        if wa: wa.stdin.write(al.tobytes())
        n += 1
for pr in (wr, wa):
    if pr: pr.stdin.close(); pr.wait()
print(f"{n} quadros -> {a.out} ({dev})")
