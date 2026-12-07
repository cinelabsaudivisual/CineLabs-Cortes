#!/usr/bin/env python3
"""Reenquadra 16:9 -> 9:16 por recorte lateral (sem inventar pixels alem da escala final).

Uso: reframe.py src ss dur out [--modo vertical|nativo] [--modelo curto|longo] [--log reenquadro.json]
  vertical: saida 1080x1920 (recorte de 607x1080 ampliado 1.78x se a fonte for 1080p)
  nativo:   saida do tamanho do recorte (ex.: 606x1080), sem ampliar

Recursos: varios rostos; falante ativo pelo movimento da boca (com histerese); recorte que abrange o grupo quando
cabe; corte de camera detectado (o enquadramento NAO desliza entre planos); camera parada enquanto o rosto fica
dentro de uma zona morta.
"""
import argparse, json, subprocess, sys
from pathlib import Path
import cv2, numpy as np, mediapipe as mp
from mediapipe.tasks import python as P
from mediapipe.tasks.python import vision as V

MOD = Path(__file__).resolve().parent.parent / "modelos"
ap = argparse.ArgumentParser()
ap.add_argument("src"); ap.add_argument("ss", type=float); ap.add_argument("dur", type=float); ap.add_argument("out")
ap.add_argument("--modo", default="vertical", choices=["vertical", "nativo"])
ap.add_argument("--modelo", default="auto", choices=["auto", "curto", "longo"])
ap.add_argument("--log")
ap.add_argument("--falante", help="json [{\"de\":s,\"ate\":s,\"x\":0..1}] forca o centro do recorte (tempo relativo ao inicio do corte)")
a = ap.parse_args()

def mk(nome):
    m = MOD / ("face_detection_short_range.tflite" if nome == "curto" else "face_detection_full_range_sparse.tflite")
    return V.FaceDetector.create_from_options(V.FaceDetectorOptions(base_options=P.BaseOptions(model_asset_path=str(m)), min_detection_confidence=0.5))
cap = cv2.VideoCapture(a.src); fps = cap.get(5); W = int(cap.get(3)); H = int(cap.get(4))
modelo = a.modelo
if modelo == "auto":  # sonda 20 quadros espalhados: rosto pequeno/distante => modelo de longo alcance
    d0, hits = mk("curto"), 0
    for k in range(20):
        cap.set(cv2.CAP_PROP_POS_MSEC, (a.ss + a.dur * k / 20) * 1000); ok, f = cap.read()
        if ok:
            s_ = cv2.resize(f, (960, int(960 * f.shape[0] / f.shape[1])))
            hits += len(d0.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(s_, cv2.COLOR_BGR2RGB))).detections) > 0
    modelo = "curto" if hits >= 14 else "longo"
det = mk(modelo)
assert min(W, H) >= 1080, f"fonte {W}x{H} abaixo de 1080p"
cap.set(cv2.CAP_PROP_POS_MSEC, a.ss * 1000)
N = int(a.dur * fps); STEP = 3; DW = 960; sc = W / DW
cw = int(H * 9 / 16) // 2 * 2

# ---------------------------------------------------------------- passada 1: cortes, rostos, boca
CUT_THR = 30
cutd = []
cuts = []                     # indices de quadro onde um novo plano comeca
samples = []                  # (frame, [rostos]) ; rosto = dict(cx,x0,x1,cy,w,id,mov)
prev_thumb, prev_gray, tracks, nid = None, None, [], 0
for i in range(N):
    ok, f = cap.read()
    if not ok: N = i; break
    th = cv2.resize(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY), (64, 36), interpolation=cv2.INTER_AREA).astype(np.int16)
    dth = float(np.abs(th - prev_thumb).mean()) if prev_thumb is not None else 0.0
    if dth > 18: cutd.append((i, round(dth, 1)))
    if dth > CUT_THR:
        cuts.append(i); tracks = []; prev_gray = None
    prev_thumb = th
    if i % STEP: continue
    s = cv2.resize(f, (DW, int(DW * H / W))); g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY); g = cv2.GaussianBlur(g, (3, 3), 0)
    r = det.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(s, cv2.COLOR_BGR2RGB)))
    faces = []
    for d in r.detections:
        b = d.bounding_box
        fx0, fy0, fw, fh = int(b.origin_x), int(b.origin_y), int(b.width), int(b.height)
        X0, Y0, FW, FH = int(fx0 * sc), int(fy0 * sc), int(fw * sc), int(fh * sc)   # caixa em resolucao total
        def roi(ya, yb, xa=.2, xb=.8):
            return (max(0, Y0 + int(FH * ya)), min(H, Y0 + int(FH * yb)), max(0, X0 + int(FW * xa)), min(W, X0 + int(FW * xb)))
        def mv(R):
            y0, y1, x0, x1 = R
            if prev_gray is None or y1 <= y0 or x1 <= x0: return 0.0
            return float(np.abs(g[y0:y1, x0:x1].astype(np.int16) - prev_gray[y0:y1, x0:x1].astype(np.int16)).mean())
        mov = max(0.0, mv(roi(.62, 1.0)) - 0.8 * mv(roi(.10, .45)))   # boca menos movimento da cabeca
        cx = (fx0 + fw / 2) * sc
        best, bd = None, 0.12 * DW * sc
        for t in tracks:
            dd = abs(t["cx"] - cx)
            if dd < bd: best, bd = t, dd
        if best is None:
            best = {"id": nid, "ema": 0.0}; nid += 1
        best["cx"] = cx; best["ema"] = 0.65 * best["ema"] + 0.35 * mov
        faces.append({"id": best["id"], "cx": cx, "x0": fx0 * sc, "x1": (fx0 + fw) * sc, "w": fw * sc, "ema": best["ema"], "_t": best})
    tracks = [f_["_t"] for f_ in faces]
    prev_gray = g
    samples.append((i, faces))
cap.release()

# ---------------------------------------------------------------- alvo de camera por amostra
shots, start = [], 0
cut_set = sorted(cuts)
bounds = [0] + cut_set + [N]
for k in range(len(bounds) - 1):
    shots.append((bounds[k], bounds[k + 1]))

HOLD = 40.0   # zona morta em px
targets = {}  # frame -> alvo
info = {"cortes_de_camera": cut_set, "diffs_acima_de_18": cutd[:40], "planos": [], "trocas_de_falante": 0, "amostras_sem_rosto": 0, "max_rostos": 0}
for (s0, s1) in shots:
    cur, cand, cand_n, held, last = None, None, 0, None, W / 2
    nfaces_max, switches = 0, 0
    for (i, faces) in samples:
        if not (s0 <= i < s1): continue
        info["max_rostos"] = max(info["max_rostos"], len(faces)); nfaces_max = max(nfaces_max, len(faces))
        if not faces:
            info["amostras_sem_rosto"] += 1
            tgt = last
        elif len(faces) == 1:
            tgt = faces[0]["cx"]; cur = faces[0]["id"]
        else:
            lo, hi = min(f["x0"] for f in faces), max(f["x1"] for f in faces)
            if hi - lo <= 0.8 * cw:
                tgt = (lo + hi) / 2
            else:
                ids = {f["id"]: f for f in faces}
                top = max(faces, key=lambda f: f["ema"])
                if cur not in ids:
                    cur = top["id"]; cand = None
                elif top["id"] != cur and top["ema"] > 1.6 * ids[cur]["ema"] and top["ema"] > 1.5:
                    cand_n = cand_n + 1 if cand == top["id"] else 1; cand = top["id"]
                    if cand_n >= 4:
                        cur = cand; cand_n = 0; switches += 1
                else:
                    cand, cand_n = None, 0
                tgt = ids[cur]["cx"]
        last = tgt
        targets[i] = tgt   # sem zona morta: o filtro nao causal abaixo ja tira o tremor e nao atrasa
    info["trocas_de_falante"] += switches
    info["planos"].append({"de": s0, "ate": s1, "max_rostos": nfaces_max, "trocas": switches})

if a.falante:
    for o in json.load(open(a.falante)):
        for i in list(targets):
            if o["de"] * fps <= i < o["ate"] * fps: targets[i] = o["x"] * W
    info["override_manual"] = True

# ---------------------------------------------------------------- caminho por quadro (suavizado dentro de cada plano)
path = np.full(N, W / 2, dtype=float)
SIG = 0.22 * fps    # desvio do filtro gaussiano CENTRADO (olha passado e futuro): segue o rosto sem atraso
def suave(ys):
    k = int(SIG * 3); pad = np.pad(ys, k, mode="edge")
    med = np.array([np.median(pad[i:i + 9]) for i in range(len(pad) - 8)]); med = np.pad(med, (4, 4), mode="edge")[:len(pad)]   # tira deteccoes isoladas erradas
    g = np.exp(-0.5 * (np.arange(-k, k + 1) / SIG) ** 2); g /= g.sum()
    return np.convolve(med, g, mode="same")[k:k + len(ys)]
for (s0, s1) in shots:
    idx = sorted(i for i in targets if s0 <= i < s1)
    if not idx: continue
    ys = np.interp(np.arange(s0, s1), idx, [targets[i] for i in idx])
    path[s0:s1] = suave(ys)

# ---------------------------------------------------------------- passada 2: escrever
OW, OH = (1080, 1920) if a.modo == "vertical" else (cw, H)
p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{OW}x{OH}", "-r", str(fps), "-i", "-",
                      "-ss", str(a.ss), "-t", str(a.dur), "-i", a.src, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-crf", "17",
                      "-preset", "veryfast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", a.out], stdin=subprocess.PIPE)
cap = cv2.VideoCapture(a.src); cap.set(cv2.CAP_PROP_POS_MSEC, a.ss * 1000)
for i in range(N):
    ok, f = cap.read()
    if not ok: break
    x0 = int(min(max(path[i] - cw / 2, 0), W - cw))
    c = f[:, x0:x0 + cw]
    if (OW, OH) != (cw, H): c = cv2.resize(c, (OW, OH), interpolation=cv2.INTER_CUBIC)
    p.stdin.write(c.tobytes())
p.stdin.close(); p.wait()
info.update({"modelo_rosto": modelo, "saida": f"{OW}x{OH}", "fator_ampliacao": round(OW / cw, 3), "recorte_px": [cw, H], "quadros": N})
if a.log: json.dump(info, open(a.log, "w"), ensure_ascii=False, indent=1)
av = " AVISO: varios rostos; falante escolhido pelo movimento da boca, conferir" if info["max_rostos"] > 1 else ""
print(f"reenquadro {OW}x{OH} (modelo {modelo}): {N} quadros; {len(cut_set)} cortes de camera; max rostos {info['max_rostos']}; trocas de falante {info['trocas_de_falante']}; "
      f"amostras sem rosto {info['amostras_sem_rosto']}/{len(samples)}; ampliacao {info['fator_ampliacao']}x" + av)
