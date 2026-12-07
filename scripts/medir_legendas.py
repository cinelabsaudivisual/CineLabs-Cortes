#!/usr/bin/env python3
"""Mede, para cada tipo de legenda, se a caixa real cai dentro da safe zone universal. Uso: medir_legendas.py V.mp4 WORDS.json SAIDA.md"""
import sys, time
sys.argv0 = sys.argv[:]
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import cortes
v, w, out = sys.argv[1], sys.argv[2], sys.argv[3]
lin = ["# Safe zone por tipo de legenda (ESTIMADA, zona universal, y=%s%%)\n" % cortes.R["legendas"]["y_percentual_centro"], "| tipo | resultado | amostras fora | maior excesso (px) | tempo |", "|---|---|---|---|---|"]
for t in cortes.R["legendas"]["tipos"]:
    t0 = time.time()
    try:
        box, rows, bad = cortes.check_safe(v, w, n=6, estilo=t)
        exc = 0
        for _, bb, ok in rows:
            exc = max(exc, box[0] - bb[0], box[1] - bb[1], bb[2] - box[2], bb[3] - box[3])
        lin.append(f"| {t} | {'APROVADO' if not bad and rows else 'REPROVADO' if rows else 'nao medido'} | {bad}/{len(rows)} | {max(0, round(exc))} | {time.time() - t0:.0f}s |")
    except Exception as e:
        lin.append(f"| {t} | ERRO {type(e).__name__} | - | - | - |")
    print(lin[-1], flush=True)
Path(out).write_text("\n".join(lin) + "\n")
