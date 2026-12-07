#!/usr/bin/env python3
"""Revisao gramatical automatica das linhas de legenda (revisao.json). Nunca troca nada sozinha:
grava `sugestao`, `certeza` e uma flag em cada linha duvidosa; a tela de revisao mostra em laranja e o usuario aceita ou nao.

Uso: gramatica.py PROJ [--glossario arquivo.txt] [--cliente NOME]
Usa `claude -p` (plano do proprio agente, custo zero) e valida a resposta antes de gravar."""
import argparse, difflib, json, re, subprocess, sys
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("proj"); ap.add_argument("--glossario"); ap.add_argument("--cliente", default="")
a = ap.parse_args()
p = Path(a.proj)
rev = json.load(open(p / "revisao.json"))


def claude(prompt, modelo="claude-sonnet-5-5"):
    r = subprocess.run(["claude", "-p", "--model", modelo, "--tools", "", "--no-session-persistence", "--output-format", "json"],
                       input=prompt, capture_output=True, text=True, timeout=300)
    d = json.loads(r.stdout) if r.stdout.strip().startswith("{") else {}
    if r.returncode or d.get("is_error"): raise RuntimeError(d.get("result") or r.stderr[-300:])
    m = re.search(r"\{.*\}", d["result"], re.S)
    if not m: raise RuntimeError("resposta sem JSON: " + d["result"][:200])
    return json.loads(m.group(0))


termos = ""
if a.glossario and Path(a.glossario).exists():
    certos = sorted({l.split("|")[1].strip() for l in open(a.glossario) if "|" in l and not l.startswith("#")})
    termos = ", ".join(certos)

nz = lambda s: re.sub(r"[^\wÀ-ú ]", "", s).lower()
total = 0
for d in rev:
    linhas = "\n".join(f"{l['n']}: {l['texto']}" for l in d["linhas"])
    prompt = (
        "Voce revisa legendas de video em portugues do Brasil, transcritas automaticamente (podem ter erros de reconhecimento).\n"
        "Corrija SO: ortografia, acentuacao, concordancia, crase, pontuacao, maiusculas de nomes proprios e termos que o reconhecimento errou "
        "pelo contexto. Nao reescreva o estilo, nao troque sinonimos, nao mude a ordem das palavras, nao acrescente nem tire ideias.\n"
        f"Cliente/canal: {a.cliente or 'nao informado'}. Termos corretos do canal: {termos or 'nenhum'}.\n"
        "Cada linha abaixo e uma legenda. Devolva SOMENTE as linhas que precisam de mudanca, em JSON:\n"
        '{"linhas":[{"n":0,"sugestao":"texto corrigido","motivo":"curto, em portugues","certeza":"alta|duvida"}]}\n'
        '"duvida" = nome proprio, termo tecnico ou trecho ambiguo que so o usuario pode confirmar. Se nada precisa mudar: {"linhas":[]}.\n\n'
        f"LINHAS:\n{linhas}")
    try:
        out = claude(prompt)
    except Exception as ex:
        print(f"corte #{d['id']}: revisao gramatical indisponivel ({str(ex)[:120]})"); continue
    por_n = {l["n"]: l for l in d["linhas"]}
    for s in out.get("linhas", []):
        l = por_n.get(s.get("n")); sug = (s.get("sugestao") or "").strip()
        if not l or not sug or sug == l["texto"]: continue
        if abs(len(sug.split()) - len(l["texto"].split())) > 2: continue          # reescreveu demais
        if difflib.SequenceMatcher(None, nz(sug), nz(l["texto"])).ratio() < 0.6: continue
        l["sugestao"] = sug; l["certeza"] = s.get("certeza", "duvida")
        l["flags"] = l.get("flags", []) + [("gramática: " if l["certeza"] == "alta" else "confirme: ") + (s.get("motivo") or "revisar")]
        total += 1
json.dump(rev, open(p / "revisao.json", "w"), ensure_ascii=False, indent=1)
print(f"revisao gramatical: {total} linhas com sugestao em {len(rev)} cortes")
