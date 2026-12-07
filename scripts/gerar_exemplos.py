#!/usr/bin/env python3
"""Gera de uma vez TODOS os GIFs de exemplo da interface (ui/exemplos/gifs, permanentes). Pula os que ja existem.
Combinacoes: destaques = estilo x paleta x fonte; limpa = estilo x paleta x fonte de legenda (+ padrao). Uso: gerar_exemplos.py [--workers 2]"""
import sys, time, argparse
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, str(Path(__file__).parent)); import servidor as sv
ap = argparse.ArgumentParser(); ap.add_argument("--workers", type=int, default=2); a = ap.parse_args()
import caminhos; caminhos.usar_vendor()
from vtool import paleta
pals = ["padrao"] + [x["id"] for x in paleta.PRESETS]
jobs = [(e, p, f, True) for e in sv.LEGENDAS for p in pals for f in sv.FONTES] + [(e, p, f, False) for e in sv.LEGENDAS for p in pals for f in list(sv.FONTES) + ["padrao"]]
gif = lambda j: sv.HERE / "ui/exemplos/gifs" / f"{j[0]}_{j[1]}_{sv._slug(j[2]) if j[3] else 'sem' + sv._slug(j[2])}.gif"
pend = [j for j in jobs if not sv._ok(gif(j))]
print(f"{len(jobs)} combinacoes, {len(pend)} a gerar", flush=True); t0 = time.time(); ok = 0
def um(j):
    global ok
    try: r = sv._gerar(*j)
    except Exception as ex: r = None; print("ERRO", j, str(ex)[:80], flush=True)
    ok += bool(r); n = ok
    if n % 10 == 0: print(f"{n}/{len(pend)}  {time.time() - t0:.0f}s", flush=True)
with ThreadPoolExecutor(a.workers) as ex: list(ex.map(um, pend))
import shutil; shutil.rmtree(sv.HERE / "ui/exemplos/_tmp", ignore_errors=True)
print(f"pronto: {ok}/{len(pend)} em {time.time() - t0:.0f}s", flush=True)
