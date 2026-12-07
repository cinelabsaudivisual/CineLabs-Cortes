#!/usr/bin/env python3
"""Painel do projeto: um HTML estatico com cada corte (previa, gancho, destaques e motivos, legenda, medicoes) e as regras ativas.
Uso: painel.py <pasta do projeto>   (grava <proj>/painel.html; rode de novo para atualizar)"""
import html, json, re, sys
from pathlib import Path
p = Path(sys.argv[1]).resolve(); H = html.escape
def jl(f):
    try: return json.load(open(f))
    except Exception: return None
mont = jl(p / "montagem.json") or {}; sel = {str(c["id"]): c for c in (jl(p / "selecionados.json") or [])}
les = Path(__file__).resolve().parent.parent / "references/licoes-erros.md"
regras = re.findall(r"^- \*\*(T\d+[^*]*)\*\*", les.read_text(), re.M) if les.exists() else []
cards = []
for n in sorted(mont, key=int):
    d = p / f"corte_{int(n):02d}"; an = jl(d / "analise.json"); log = (d / "render.log").read_text(errors="ignore") if (d / "render.log").exists() else ""
    pv = sorted((p / "previas_v5").glob(f"corte_{int(n):02d}_*.mp4"), key=lambda f: f.stat().st_mtime)
    vid = f'<video controls preload="metadata" src="previas_v5/{pv[-1].name}"></video><div class=mut>{H(pv[-1].name)}</div>' if pv else '<div class=warn>sem previa aprovada nas medicoes</div>'
    w = jl(d / "words.json") or jl(d / "words_mont.json") or []; lines, cur = [], []
    for x in w:
        cur.append(x["w"])
        if x.get("br") or len(cur) >= 7: lines.append(" ".join(cur)); cur = []
    if cur: lines.append(" ".join(cur))
    meds = [l for l in log.splitlines() if re.match(r"(sincronia|destaques que|bordas|loudness|safe zone:|resolucao|BLOQ|AVISO)", l)]
    dest = ""
    if an:
        g = an["proposta"].get("gancho_3s", {})
        dest = f"<p><b>Tese:</b> {H(an['proposta'].get('tese',''))}</p><p><b>Gancho (3 s):</b> nota {H(str(g.get('nota')))}/10, {H(g.get('motivo',''))}</p><ol>" + "".join(f"<li><b>{H(x['palavra'].upper())}</b> <span class=mut>~{x.get('t')}s, {H(x.get('papel',''))}</span><br>{H(x.get('motivo',''))}</li>" for x in an["destaques"]) + "</ol>"
    tr = " + ".join(f"{g['e']-g['s']:.1f}s" for g in mont[n]["trechos"])
    cards.append(f"<section><h2>Corte #{n} <span class=mut>{mont[n]['dur']} s, trechos {tr}, nota {sel.get(n,{}).get('nota','?')}</span></h2><div class=grid><div>{vid}</div><div>{dest}</div><div><h3>Legenda</h3><pre>{H(chr(10).join(lines))}</pre><h3>Medicoes</h3><pre>{H(chr(10).join(meds)) or 'sem render'}</pre></div></div></section>")
doc = f"""<!doctype html><meta charset=utf-8><title>CineLabs-Cortes, painel</title><style>
body{{background:#0b0f0d;color:#e8efe9;font:15px/1.5 system-ui;margin:0;padding:24px 32px}}h1{{font-size:22px}}h2{{font-size:18px;border-top:1px solid #1f2a25;padding-top:18px}}h3{{font-size:13px;color:#34d399;margin:12px 0 4px}}
.grid{{display:grid;grid-template-columns:260px 1fr 1fr;gap:20px}}video{{width:260px;border-radius:10px;background:#000}}.mut{{color:#7e8f86;font-size:12px;font-weight:400}}.warn{{color:#fbbf24}}
pre{{white-space:pre-wrap;background:#111916;padding:10px;border-radius:8px;font-size:12px}}li{{margin-bottom:6px}}details{{margin-top:24px}}summary{{cursor:pointer;color:#34d399}}</style>
<h1>CineLabs-Cortes, painel do EP 07</h1><p class=mut>Gerado pela ferramenta a partir dos arquivos do projeto. Paleta esmeralda-ouro, legenda editorial-highlight, destaque Anton.</p>
{''.join(cards)}<details><summary>{len(regras)} erros registrados que a ferramenta agora evita</summary><ul>{''.join(f'<li>{H(r)}</li>' for r in regras)}</ul></details>"""
(p / "painel.html").write_text(doc); print(p / "painel.html")
