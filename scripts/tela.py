#!/usr/bin/env python3
"""Tela de revisao (a interface original, estilo CapCut) atualizada com o ESTADO ATUAL: cada corte com a previa final em 9:16 e
as linhas da legenda com os tempos ja sincronizados (words.json), editaveis. Uso: tela.py <pasta do projeto>"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import cortes
p = Path(sys.argv[1]).resolve(); mont = json.load(open(p / "montagem.json")); cortes_ = []
for n in sorted(mont, key=int):
    d = p / f"corte_{int(n):02d}"; w = json.load(open(d / "words.json")) if (d / "words.json").exists() else json.load(open(d / "words_mont.json"))
    pv = sorted((p / "previas_v5").glob(f"corte_{int(n):02d}_*.mp4"), key=lambda f: f.stat().st_mtime)
    linhas, cur, k = [], [], 0
    for x in w:
        cur.append(x)
        if x.get("br") or len(cur) >= 7:
            k += 1; linhas.append({"n": k, "t": cur[0]["s"], "texto": " ".join(y["w"] for y in cur), "duvida": [], "sugestao": ""}); cur = []
    if cur: k += 1; linhas.append({"n": k, "t": cur[0]["s"], "texto": " ".join(y["w"] for y in cur), "duvida": [], "sugestao": ""})
    cortes_.append({"id": int(n), "dur": mont[n]["dur"], "video": f"previas_v5/{pv[-1].name}" if pv else "", "linhas": linhas})
(p / "revisao_tela.html").write_text(cortes.TELA_REVISAO.replace("__DADOS__", json.dumps(cortes_, ensure_ascii=False)))
print(p / "revisao_tela.html", [(c["id"], c["video"] or "sem previa") for c in cortes_])
