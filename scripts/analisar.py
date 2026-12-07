#!/usr/bin/env python3
"""Inteligencia editorial da ferramenta: le o texto do corte e ESCOLHE os destaques por importancia, com critica.
Duas chamadas ao Claude headless (usa o plano do proprio agente, sem chave nem API paga):
  1) PROPOE: papel de cada frase (gancho, setup, prova, virada, fechamento), teste dos 3 s e 8 a 12 palavras de destaque com contexto e motivo;
  2) CRITICA: um diretor revisa a lista (conceito x modificador, palavra mais forte na mesma frase, generica, cobertura) e devolve a lista final.
Depois uma validacao deterministica (palavra existe no texto, 5+ letras, fora das classes proibidas) e a gravacao de analise.json, analise.md e pool.json.
Uso: analisar.py words.json corte_dir [--assunto "texto"]"""
import argparse, json, re, subprocess, sys, unicodedata
from pathlib import Path

RUBRICA = """CRITERIO DE PALAVRA DE DESTAQUE (viralidade em video vertical, sem som tambem deve funcionar):
- Destaque so a palavra que carrega o que o espectador precisa GUARDAR: (1) o conceito afirmado ou negado, (2) a virada/contraste, (3) o risco ou o que esta em jogo, (4) o termo-chave da prova (numero, nome do mecanismo, substancia), (5) a resposta/promessa.
- Em expressao com modificador, destaque o CONCEITO, nao o modificador: em "segundo cerebro" a palavra e CEREBRO; em "gas oxidativo" e OXIDATIVO so se o oxidativo for a ideia, senao GAS.
- Nunca: artigos, preposicoes, verbos auxiliares, quantificadores e ordinais (TANTAS, MUITAS, OUTRAS, SEGUNDO, PRIMEIRO), verbos genericos (AJUDAR, PASSAR, FAZER, PODE), conectivos.
- A ENTIDADE CENTRAL do corte (o tema que o espectador procura: AUTISMO/AUTISTA, INTESTINO, OZONIO...) e candidata FORTE: destaque-a na primeira vez que aparece no gancho e de novo quando for o objeto de uma afirmacao nova. Nunca a descarte so por ser o assunto do video; so evite repeti-la em frases seguidas sem afirmacao nova.
- No maximo uma palavra por frase. Prefira palavras de 5 a 10 letras (mais de 11 nao cabem na tela), concretas e pronunciadas com enfase.
- Pelo menos UMA palavra deve cair nos primeiros 3 segundos, e deve ser a do gancho.
- Se o gancho NEGA ou AFIRMA um conceito ("X nao e Y", "o intestino e o segundo cerebro"), o destaque do gancho e o conceito negado/afirmado (Y = CEREBRO), nao o sujeito X. O sujeito pode ser destacado mais tarde.
- Palavras da mesma raiz (IMPORTANCIA/IMPORTANTE) nao entram juntas; destaques ficam a 3,4 s ou mais um do outro (se dois competem, fica o de maior importancia).
- Informe o CONTEXTO: 2 a 4 palavras seguidas do texto que contem a palavra, para escolher a ocorrencia certa (a palavra pode repetir)."""

def norm(x):
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFD", x.lower()).encode("ascii", "ignore").decode())

PROIBIDAS = {norm(x) for x in """segundo primeiro terceiro outras outros outra outro muitas muitos muita muito tantas tantos tanta tanto algumas alguns
todas todos cada qualquer ajudar passar fazer pode podem poder ficar tendo estar esta estao porque quando entao tambem ainda sempre nunca agora aquele aquela
esse essa isso aquilo quanto mais menos pessoa pessoas coisa coisas
estude estudar procure procura procurar pare parar busca buscar entre vamos veja vejam olha chamando querer valorizar esquecendo alternativas possivel possivelmente produzida produzido quantas quantos quanta consegue conseguem consigo""".split()}

def claude(prompt, modelo="claude-sonnet-5-5"):
    r = subprocess.run(["claude", "-p", "--model", modelo, "--tools", "", "--no-session-persistence", "--output-format", "json"], input=prompt, capture_output=True, text=True, timeout=300)
    d = json.loads(r.stdout) if r.stdout.strip().startswith("{") else {}
    if r.returncode or d.get("is_error"): raise RuntimeError(d.get("result") or r.stderr[-300:])
    txt = d["result"]
    m = re.search(r"\{.*\}", txt, re.S)
    if not m: raise RuntimeError(f"resposta sem JSON: {txt[:300]}")
    return json.loads(m.group(0))

def _texto(words):
    linhas, cur = [], []
    for k, w in enumerate(words):
        cur.append(w)
        prox = words[k + 1]["s"] - w["e"] if k + 1 < len(words) else 9
        if re.search(r"[.?!]$", w["w"]) or prox >= 0.4 or len(cur) >= 12: linhas.append(cur); cur = []
    if cur: linhas.append(cur)
    return "\n".join(f"[{l[0]['s']:.1f}s] " + " ".join(x["w"] for x in l) for l in linhas)

def _gravar(words, out, a, b):
    out = Path(out); final, rej = [], []
    vocab = {norm(x["w"]) for x in words}
    for d in b["destaques"]:
        n = norm(d["palavra"])
        if n not in vocab: rej.append({"palavra": d["palavra"], "motivo": "nao esta no texto"}); continue
        if len(n) < 5 or n in PROIBIDAS: rej.append({"palavra": d["palavra"], "motivo": "classe proibida ou curta demais"}); continue
        if any(norm(f["palavra"]) == n and f.get("contexto") == d.get("contexto") for f in final): continue
        final.append(d)
    final = [d for d in final if len(norm(d["palavra"])) <= 11] + [d for d in final if len(norm(d["palavra"])) > 11][:0]   # >11 letras nao cabem (T50)
    final.sort(key=lambda d: -(d.get("importancia") or 0)); validas = list(final); keep = []
    for d in final:   # espaco minimo e raiz repetida: vence a de maior importancia
        n = norm(d["palavra"]); t = d.get("t") or 0
        if any(abs(t - (k.get("t") or 0)) < 3.4 or n[:6] == norm(k["palavra"])[:6] for k in keep):
            rej.append({"palavra": d["palavra"], "motivo": "perto demais de outro destaque mais importante ou mesma raiz"}); continue
        keep.append(d)
    reserva = [d for d in validas if d not in keep[:8]]   # alem das 8 do analise.md, o pool.json leva as demais validas como reserva (T47)
    final = sorted(keep[:8], key=lambda d: d.get("t") or 0)   # regra do usuario: 5 a 8 por corte, os de maior importancia
    if len(final) < 4: sys.exit(f"analise reprovada: so {len(final)} destaques validos (minimo 4 do modelo; o resto vem da reserva automatica)")
    # reserva automatica (T50): substantivos provaveis do proprio texto (6 a 10 letras, sem terminacao de verbo), depois das escolhidas por sentido
    ja = {norm(d["palavra"]) for d in validas}; auto = []
    for x in words:
        n_ = norm(x["w"]); bruto = re.sub(r"[^\wÀ-ú]", "", x["w"]).lower()
        if 6 <= len(n_) <= 10 and n_ not in PROIBIDAS and n_ not in ja and not re.search(r"(ar|er|ir|ando|endo|indo|ou|am|ava|iam|ia|mente|aram|eram)$", n_) and n_ not in {norm(a) for a in auto}:
            auto.append(bruto)
        if len(auto) >= 12: break
    if not any((d.get("t") or 99) <= 3.2 for d in final): print("AVISO: nenhum destaque nos primeiros 3 s (gancho sem destaque)")
    res = {"proposta": a, "critica": {"rejeitadas": b.get("rejeitadas", []) + rej, "parecer": b.get("parecer", "")}, "destaques": final}
    json.dump(res, open(out / "analise.json", "w"), ensure_ascii=False, indent=1)
    json.dump({"palavras": [d["palavra"].lower() for d in sorted(final, key=lambda d: -(d.get("importancia") or 0))  + reserva] + auto}, open(out / "pool.json", "w"), ensure_ascii=False)   # formato do _escolher_destaques: palavras por prioridade (T45)
    md = [f"# Analise do corte (gerada pela ferramenta)\n**Tese:** {a.get('tese','')}\n", "## Papel de cada frase"]
    md += [f"- {f.get('t')}s **{f.get('papel')}**: {f.get('resumo')}" for f in a.get("frases", [])]
    g = a.get("gancho_3s", {}); md += [f"\n## Teste dos 3 s: nota {g.get('nota')}/10\n{g.get('motivo','')}\nMelhoria: {g.get('melhoria','')}", "\n## Destaques (ordem de importancia)"]
    md += [f"{i+1}. **{d['palavra'].upper()}** (\"{d.get('contexto','')}\", ~{d.get('t')}s): {d.get('papel')}. {d.get('motivo')}" for i, d in enumerate(final)]
    md += ["\n## Rejeitadas pela critica"] + [f"- {r['palavra']}: {r['motivo']}" for r in res["critica"]["rejeitadas"]] + [f"\n**Parecer:** {res['critica']['parecer']}"]
    (out / "analise.md").write_text("\n".join(md))
    print(f"analise: {len(final)} destaques por importancia: " + ", ".join(d["palavra"].upper() for d in final))

def pedido(words_json, out, assunto=""):
    """Sem claude -p autenticado: grava o pedido completo (rubrica + texto + esquema + roteiro de critica) para o agente da sessao responder."""
    words = json.load(open(words_json)); texto = _texto(words)
    ctx = f"Assunto do video: {assunto}\n" if assunto else ""
    esquema = ('{"tese":"...","frases":[{"t":0.0,"papel":"gancho|setup|prova|virada|fechamento","resumo":"..."}],"gancho_3s":{"nota":0,"motivo":"...","melhoria":"..."},'
               '"destaques":[{"palavra":"cerebro","contexto":"segundo cerebro","t":3.0,"papel":"conceito negado","motivo":"...","importancia":10}],'
               '"rejeitadas":[{"palavra":"...","motivo":"..."}],"parecer":"2 linhas"}')
    p = (f"ANALISE EDITORIAL DO CORTE\n{ctx}\n{RUBRICA}\n\nTEXTO (tempo de cada linha):\n{texto}\n\n"
         "PASSO 1: proponha 14 a 18 palavras. PASSO 2 (critica obrigatoria, por palavra): se eu tirar o destaque o espectador perde o ponto? Ha na mesma frase palavra mais importante? E conceito ou modificador? "
         "E generica ou repetida? Ha destaque do gancho nos 3 primeiros segundos? Troque, remova e ordene; devolva a lista FINAL de 10 a 12 e liste as rejeitadas com motivo.\n"
         f"Grave SOMENTE JSON neste formato em analise_resposta.json: {esquema}")
    (Path(out) / "analise_pedido.txt").write_text(p); print(f"pedido gravado em {Path(out)/'analise_pedido.txt'}; responder em analise_resposta.json e rodar com --resposta")

def principal(words_json, out, assunto=""):
    words = json.load(open(words_json)); out = Path(out)
    linhas, cur = [], []
    for k, w in enumerate(words):
        cur.append(w)
        prox = words[k + 1]["s"] - w["e"] if k + 1 < len(words) else 9
        if re.search(r"[.?!]$", w["w"]) or prox >= 0.4 or len(cur) >= 12: linhas.append(cur); cur = []
    if cur: linhas.append(cur)
    texto = "\n".join(f"[{l[0]['s']:.1f}s] " + " ".join(x["w"] for x in l) for l in linhas)
    ctx = f"Assunto do video: {assunto}\n" if assunto else ""
    esquema = ('{"tese":"...","frases":[{"t":0.0,"papel":"gancho|setup|prova|virada|fechamento","resumo":"..."}],'
               '"gancho_3s":{"nota":0,"motivo":"...","melhoria":"..."},'
               '"destaques":[{"palavra":"cerebro","contexto":"segundo cerebro","t":3.0,"papel":"conceito negado","motivo":"...","importancia":10}]}')
    p1 = (f"Voce e editor de cortes verticais (Reels/Shorts) e analista de viralidade. Leia o texto do corte e analise em profundidade.\n{ctx}\n{RUBRICA}\n\n"
          f"TEXTO DO CORTE (tempo de cada linha entre colchetes):\n{texto}\n\n"
          f"Responda SOMENTE com JSON neste formato: {esquema}\nDevolva de 14 a 16 destaques candidatos (a maioria com 5 a 10 letras), do mais ao menos importante, palavras COPIADAS do texto.")
    a = claude(p1)
    p2 = (f"Voce e um diretor critico de edicao. Revise a escolha abaixo SEM piedade.\n{ctx}\n{RUBRICA}\n\nTEXTO:\n{texto}\n\nESCOLHA PROPOSTA:\n{json.dumps(a['destaques'], ensure_ascii=False)}\n\n"
          "Para cada palavra pergunte: se eu tirar o destaque, o espectador perde o ponto? Existe na mesma frase uma palavra mais importante? A palavra e o conceito ou so um modificador? "
          "E generica ou repetida demais? Os 3 primeiros segundos tem destaque do gancho? Troque, remova e ordene. "
          'Responda SOMENTE com JSON: {"destaques":[mesmo formato, lista final de 10 a 12 candidatos, do mais ao menos importante, sem repetir raiz],"rejeitadas":[{"palavra":"...","motivo":"..."}],"parecer":"2 linhas sobre a forca deste corte"}')
    b = claude(p2)
    _gravar(words, out, a, b)

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("words"); ap.add_argument("out"); ap.add_argument("--assunto", default=""); ap.add_argument("--resposta")
    a = ap.parse_args()
    if a.resposta:
        r = json.load(open(a.resposta)); _gravar(json.load(open(a.words)), a.out, r, r)
    else:
        try: principal(a.words, a.out, a.assunto)
        except RuntimeError as e: print(f"claude -p indisponivel ({str(e)[:120]}); gerando pedido para o agente da sessao"); pedido(a.words, a.out, a.assunto)
