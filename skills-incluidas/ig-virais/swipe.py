#!/usr/bin/env python3
"""
swipe.py - põe em ranking os Reels que você anotou pelo quanto cada um passou
da média da própria conta, dá nome à fórmula de gancho de cada um, compara o
terço de cima com o de baixo e grava o arquivo de virais.

O ponto deste script é uma correção só: view crua não é prova. Uma conta de 2
milhões de seguidores fazendo 400 mil views teve um dia fraco. Uma conta de 4
mil seguidores fazendo 400 mil views achou alguma coisa. Aqui o ranking é pelo
múltiplo sobre a base da própria conta, a única versão de "viralizou" que
ensina alguma coisa que dá pra copiar.

A entrada é um arquivo separado por TAB, que você preenche enquanto navega, um
Reels por linha, com uma linha de cabeçalho dando nome às colunas:

    conta     seguidores   mediana   views    gancho                          na tela              tamanho  chamada
    @alguem   48 mil       11 mil    412 mil  ninguém te conta que os seus... SEUS 30 VÃO FLOPAR   28       comenta REELS

`mediana` é a view típica dos Reels recentes daquela conta, e é a base melhor.
Se você só tiver `seguidores`, deixe a mediana de fora que o script avisa.
`gancho` é a primeira frase do Reels, falada ou na tela, nas palavras da pessoa.
`na tela`, `tamanho` (segundos, ou 1:05) e `chamada` (o pedido do fim) são
opcionais. Com elas, a comparação do terço de cima com o de baixo mostra também
a tela, o tamanho do vídeo e o pedido, e elas vão pro arquivo de virais.
Os números podem vir como o Instagram mostra: 412 mil, 1,2 mi, 48K, 3.400.

Uso
  python3 swipe.py anotados.tsv
  python3 swipe.py anotados.tsv --out ~/.instagram-agent/virais.md
  python3 swipe.py anotados.tsv --json
"""

import argparse
import json
import os
import re
import statistics
import sys
import unicodedata

for _fluxo in (sys.stdout, sys.stderr):
    try:
        _fluxo.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

HERE = os.path.dirname(os.path.abspath(__file__))
HOOKS = os.path.join(HERE, "..", "ig-reels", "hooks.json")
WORD_RE = re.compile(r"[\w$%'’-]+")
NUMERO_RE = re.compile(r"\d|\b(?:dois|duas|tr[eê]s|quatro|cinco|seis|sete|oito|nove|dez|doze|quinze|"
                       r"vinte|trinta|quarenta|cinquenta|cem|mil|milh[aã]o|milh[oõ]es)\b", re.IGNORECASE)

try:                                              # opcional: dá nota aos ganchos também
    sys.path.insert(0, os.path.join(HERE, "..", "ig-reels"))
    from hookscore import run as score_hook       # noqa: E402
except Exception:                                 # ig-virais copiada sozinha
    score_hook = None

COLUNAS = {
    "conta": "conta", "account": "conta", "perfil": "conta",
    "seguidores": "seguidores", "followers": "seguidores",
    "mediana": "mediana", "median": "mediana", "media": "mediana",
    "views": "views", "visualizacoes": "views", "visualizações": "views", "plays": "views",
    "gancho": "gancho", "hook": "gancho",
    "na tela": "tela", "tela": "tela", "texto na tela": "tela", "cartela": "tela",
    "tamanho": "tamanho", "duracao": "tamanho", "segundos": "tamanho",
    "chamada": "chamada", "pedido": "chamada", "cta": "chamada",
}
OPCIONAIS = (("tela", "na tela"), ("tamanho", "tamanho"), ("chamada", "chamada"))

# o pedido do fim, na ordem em que é procurado ("salva e manda pro pai" conta como salva)
PEDIDOS = [
    ("comenta", r"coment|\bme conta\b|\bresponde"),
    ("direct", r"\bdirect\b|\bdm\b|\binbox\b|whats|\bchama\b|mensagem"),
    ("salva", r"\bsalv"),
    ("manda pra alguém", r"\bmanda\b.*\bpr[ao]s?\b|compartilh|\bmarca\b|\benvia"),
    ("segue", r"\bsegu[ei]"),
    ("legenda ou link", r"legenda|\blink\b|\bbio\b"),
]


def sem_acento(texto):
    return "".join(c for c in unicodedata.normalize("NFD", texto)
                   if unicodedata.category(c) != "Mn")


def numero(texto):
    """'412 mil' -> 412000, '1,2 mi' -> 1200000, '48K' -> 48000, '3.400' -> 3400."""
    t = sem_acento((texto or "").strip().lower()).replace(" ", " ")
    if not t:
        return None
    m = re.match(r"^([\d.,]+)\s*(mil|k|mi|milhao|milhoes|m|bi|b)?\b", t)
    if not m:
        digitos = re.sub(r"[^\d]", "", t)
        return int(digitos) if digitos else None
    corpo, sufixo = m.group(1), m.group(2)
    if sufixo:
        valor = float(corpo.replace(".", "").replace(",", ".")) if "," in corpo else float(corpo)
        mult = {"mil": 1e3, "k": 1e3, "mi": 1e6, "milhao": 1e6, "milhoes": 1e6, "m": 1e6,
                "bi": 1e9, "b": 1e9}[sufixo]
        return int(round(valor * mult))
    return int(re.sub(r"[^\d]", "", corpo) or 0)


def segundos(texto):
    """'31' -> 31, '31 s' -> 31, '0:31' -> 31, '1:05' -> 65, '1 min 5 s' -> 65, '45,5' -> 45.5."""
    t = sem_acento((texto or "").strip().lower())
    if not t:
        return None
    m = re.fullmatch(r"(\d+):(\d{1,2})", t)
    if m:
        return float(int(m.group(1)) * 60 + int(m.group(2)))
    total, achou = 0.0, False
    for valor, unidade in re.findall(r"(\d+(?:[.,]\d+)?)\s*(min|m|seg|s)?", t):
        n = float(valor.replace(",", "."))
        total += n * 60 if unidade in ("min", "m") else n
        achou = True
    return total if achou else None


def tipo_pedido(texto):
    if not texto:
        return None
    t = sem_acento(texto.lower())
    for nome, padrao in PEDIDOS:
        if re.search(padrao, t):
            if nome == "comenta" and re.search(r"coment\w*\s+[A-ZÁÀÂÃÉÊÍÓÔÕÚÇ]{3,}\b", texto):
                return "comenta PALAVRA"
            return nome
    return "outro"


def tem_numero(texto):
    return bool(texto) and bool(NUMERO_RE.search(texto))


def br(x, casas=1):
    """número com vírgula, sem ',0' sobrando: 11.0 -> '11', 8.5 -> '8,5'."""
    if x is None:
        return "-"
    s = f"{x:.{casas}f}".replace(".", ",")
    return s.rstrip("0").rstrip(",") if "," in s else s


def vezes(m):
    return (f"{m:.1f}".replace(".", ",") + "x") if m is not None else "?"


def plural(n, um, varios):
    return f"{n} {um if n == 1 else varios}"


def mil(n):
    return f"{n:,}".replace(",", ".")


def load_formulas(path):
    try:
        d = json.load(open(path, encoding="utf-8"))
    except Exception:
        return None
    by_id = {h["id"]: h for h in d["hooks"]}
    order = d.get("classify_order") or sorted(by_id)
    return [(by_id[i]["id"], by_id[i]["name"],
             re.compile(by_id[i]["match"], re.IGNORECASE)) for i in order if i in by_id]


def classify(hook, formulas):
    if not formulas:
        return None, "sem nome"
    for fid, name, pattern in formulas:
        if pattern.search(hook):
            return fid, name
    return None, "sem nome"


def coluna(nome):
    n = re.sub(r"\s+", " ", re.sub(r"\(.*?\)", "", nome)).strip().lower()
    return COLUNAS.get(sem_acento(n), COLUNAS.get(n, n))


def read_rows(path):
    raw = sys.stdin.read() if path == "-" else open(path, encoding="utf-8").read()
    lines = [l for l in raw.splitlines() if l.strip() and not l.lstrip().startswith("#")]
    if not lines:
        return []
    head = [coluna(c) for c in lines[0].split("\t")]
    if "views" in head and "gancho" in head:
        cols, body = head, lines[1:]
    else:
        cols, body = ["conta", "seguidores", "views", "gancho"], lines
    rows = []
    for line in body:
        cells = line.split("\t")
        if len(cells) < len(cols):
            cells += [""] * (len(cols) - len(cells))
        r = dict(zip(cols, [c.strip() for c in cells]))
        r["views"] = numero(r.get("views", "")) or 0
        for k in ("seguidores", "mediana"):
            r[k] = numero(r.get(k, ""))
        r["tamanho"] = segundos(r.get("tamanho", ""))
        for k in ("tela", "chamada"):
            r[k] = (r.get(k) or "").strip() or None
        if r["views"] and r.get("gancho"):
            rows.append(r)
    return rows


def faixa(m):
    m = round(m, 1)                               # a mesma conta que aparece na tela
    if m >= 3:
        return "ACIMA DE 3x (sinal)"
    if m >= 1.5:
        return "DE 1,5x A 3x"
    return "ABAIXO DE 1,5x (o dia normal da conta)"


def analyse(rows, formulas):
    used_median = any(r.get("mediana") for r in rows)
    for r in rows:
        base = r.get("mediana") or r.get("seguidores") or 0
        r["base"] = base
        r["multiplo"] = round(r["views"] / base, 2) if base else None
        r["formula_id"], r["formula"] = classify(r["gancho"], formulas)
        r["palavras"] = len(WORD_RE.findall(r["gancho"]))
        r["gancho_com_numero"] = tem_numero(r["gancho"])
        r["tela_palavras"] = len(WORD_RE.findall(r["tela"])) if r["tela"] else None
        r["tela_com_numero"] = tem_numero(r["tela"]) if r["tela"] else None
        r["pedido"] = tipo_pedido(r["chamada"])
        if score_hook:
            _, overall, verdict, _ = score_hook(r["gancho"])
            r["nota_gancho"], r["veredito_gancho"] = round(overall, 1), verdict
        else:
            r["nota_gancho"], r["veredito_gancho"] = None, None
    ranked = sorted(rows, key=lambda r: -(r["multiplo"] or 0))
    third = max(1, len(ranked) // 3)
    top, bottom = ranked[:third], ranked[-third:]
    anotadas = [k for k, _ in OPCIONAIS if any(r.get(k) is not None for r in ranked)]

    def med(items, key):
        vals = [i[key] for i in items if i.get(key) is not None]
        return round(statistics.median(vals), 1) if vals else None

    def lado(items):
        out = {"nota_gancho": med(items, "nota_gancho"), "palavras": med(items, "palavras"),
               "gancho_com_numero": [sum(1 for i in items if i["gancho_com_numero"]), len(items)]}
        if "tamanho" in anotadas:
            out["tamanho"] = med(items, "tamanho")
        if "tela" in anotadas:
            com_tela = [i for i in items if i["tela"]]
            out["tela_palavras"] = med(com_tela, "tela_palavras")
            out["tela_com_numero"] = [sum(1 for i in com_tela if i["tela_com_numero"]), len(com_tela)]
        if "chamada" in anotadas:
            conta = {}
            for i in items:
                if i["pedido"]:
                    conta[i["pedido"]] = conta.get(i["pedido"], 0) + 1
            out["pedido"] = sorted(conta.items(), key=lambda kv: (kv[0] == "outro", -kv[1]))
        return out

    no_topo = {}
    for r in top:
        d = no_topo.setdefault((r["formula_id"], r["formula"]), {"n": 0, "contas": set()})
        d["n"] += 1
        d["contas"].add(r.get("conta", ""))
    formulas_no_topo = []
    for (fid, nome), d in sorted(no_topo.items(), key=lambda kv: (kv[0][1] == "sem nome", -kv[1]["n"])):
        formulas_no_topo.append({
            "id": fid, "formula": nome, "em_cima": d["n"], "contas": sorted(d["contas"]),
            "embaixo": sum(1 for r in bottom if r["formula"] == nome)})
    return {
        "base": "mediana da conta" if used_median else "número de seguidores",
        "n": len(ranked),
        "contas": len({r.get("conta", "") for r in ranked}),
        "sem_mediana": sum(1 for r in ranked if not r.get("mediana")),
        "terco": third,
        "reels": ranked,
        "formulas_no_topo": formulas_no_topo,
        "em_cima": lado(top),
        "embaixo": lado(bottom),
        "anotadas": anotadas,
        "sem_nome": sum(1 for r in ranked if r["formula"] == "sem nome"),
    }


def amostra(a):
    lote = f"{a['n']} Reels em {plural(a['contas'], 'conta', 'contas')}"
    if a["n"] >= 40 and a["contas"] >= 6:
        return f"{lote}: já sustenta uma afirmação."
    return f"{lote}: indício, não prova. Pra afirmar, junte uns 40 Reels de pelo menos 6 contas."


def comparacao(a):
    c, b = a["em_cima"], a["embaixo"]

    def de(par):
        return f"{par[0]} de {par[1]}"

    def pedidos(lista):
        return ", ".join(f"{nome} {n}" for nome, n in lista) or "-"

    linhas = []
    if c["nota_gancho"] is not None:
        linhas.append(("nota mediana do gancho", br(c["nota_gancho"], 0), br(b["nota_gancho"], 0)))
    linhas.append(("palavras do gancho", br(c["palavras"]), br(b["palavras"])))
    linhas.append(("gancho com número", de(c["gancho_com_numero"]), de(b["gancho_com_numero"])))
    if "tamanho" in a["anotadas"]:
        linhas.append(("tamanho do vídeo", br(c["tamanho"]) + " s", br(b["tamanho"]) + " s"))
    if "chamada" in a["anotadas"]:
        linhas.append(("pedido no fim", pedidos(c["pedido"]), pedidos(b["pedido"])))
    if "tela" in a["anotadas"]:
        linhas.append(("palavras na tela", br(c["tela_palavras"]), br(b["tela_palavras"])))
        linhas.append(("tela com número", de(c["tela_com_numero"]), de(b["tela_com_numero"])))
    w = max(len(v) for rot, v, _ in linhas if rot != "pedido no fim")
    saida = [f"  {rot:<24}em cima {v_c:<{w}}  x  embaixo {v_b}" for rot, v_c, v_b in linhas]
    faltam = [nome for k, nome in OPCIONAIS if k not in a["anotadas"]]
    if faltam:
        saida.append(f"  não anotado: {', '.join(faltam)}. Sem essa coluna, essa parte não dá pra comparar.")
    return saida


def render(a, out=sys.stdout):
    head = (f"VIRAIS  ·  {a['n']} Reels  ·  {plural(a['contas'], 'conta', 'contas')}  ·  "
            f"base: {a['base']}")
    largura = max(len(head), 78)
    print("\n" + head, file=out)
    print("=" * largura, file=out)
    w = min(30, max(len(r.get("conta", "")) for r in a["reels"]))
    agrupa = a["sem_mediana"] == 0
    grupo = None
    for r in a["reels"]:
        if agrupa and faixa(r["multiplo"]) != grupo:
            grupo = faixa(r["multiplo"])
            print(grupo, file=out)
        score = f"{r['nota_gancho']:.0f}" if r["nota_gancho"] is not None else "-"
        fid = f"#{r['formula_id']}" if r["formula_id"] else "-"
        base = f"  (mediana {mil(r['mediana'])})" if r.get("mediana") else ""
        print(f"  {vezes(r['multiplo']):>7}  gancho {score:>3}  {fid:<3} {r['formula'][:24]:<24} "
              f"{r.get('conta', '')[:w]:<{w}} {mil(r['views']):>10}{base}", file=out)
        print(f"           \"{r['gancho'][:96]}\"", file=out)
    print("-" * largura, file=out)
    quem = "o de maior múltiplo" if a["terco"] == 1 else f"os {a['terco']} de maior múltiplo"
    print(f"FÓRMULAS NO TERÇO DE CIMA  ({quem})", file=out)
    partes = []
    for f in a["formulas_no_topo"]:
        rotulo = (f"#{f['id']} " if f["id"] else "") + f["formula"] + f" x{f['em_cima']}"
        if f["em_cima"] >= 2:
            rotulo += f" em {plural(len(f['contas']), 'conta', 'contas')}, {f['embaixo']} embaixo"
        partes.append(rotulo)
    print("  " + "  ·  ".join(partes), file=out)
    com_nome = [f["em_cima"] for f in a["formulas_no_topo"] if f["id"]]
    if not com_nome:
        print("  Nenhuma fórmula com nome no terço de cima.", file=out)
    elif max(com_nome) <= 2:
        print("  Nenhuma fórmula passa de 2 vezes aqui: ainda não é descoberta.", file=out)
    print(f"  sem nome no lote: {a['sem_nome']} de {a['n']}. Lê esses na mão: é ali que se esconde "
          "uma fórmula que você ainda não tem.", file=out)
    print(f"\nTERÇO DE CIMA x TERÇO DE BAIXO  ({a['terco']} Reels de cada lado, do que foi anotado)",
          file=out)
    for linha in comparacao(a):
        print(linha, file=out)
    print(f"\nAMOSTRA  {amostra(a)}\n", file=out)


def to_markdown(a):
    lines = ["# Virais do nicho", "",
             f"{a['n']} Reels em {plural(a['contas'], 'conta', 'contas')}. "
             f"Ranking pelo múltiplo sobre a {a['base']}.", ""]
    for r in a["reels"]:
        nome = (f"#{r['formula_id']} " if r["formula_id"] else "") + r["formula"]
        lines += [f"## {vezes(r['multiplo'])}  {nome}  ({r.get('conta', '')})",
                  f"- views: {mil(r['views'])}  base: {mil(r['base'])}",
                  f"- nota do gancho: {br(r['nota_gancho'])}  palavras: {r['palavras']}",
                  f"- gancho: \"{r['gancho']}\""]
        if r["tela"]:
            lines.append(f"- na tela: \"{r['tela']}\"")
        if r["tamanho"] is not None:
            lines.append(f"- tamanho: {br(r['tamanho'])} s")
        if r["chamada"]:
            lines.append(f"- chamada: \"{r['chamada']}\"")
        lines.append("")
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser(description="Ranking dos Reels anotados pelo múltiplo sobre a conta.")
    ap.add_argument("input", nargs="?", default="-", help="arquivo TSV, ou -")
    ap.add_argument("--hooks", "--ganchos", dest="hooks", default=HOOKS, help="caminho do ig-reels/hooks.json")
    ap.add_argument("--out", help="grava também o arquivo de virais em markdown aqui")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    rows = read_rows(args.input)
    if not rows:
        print("nenhuma linha que dê pra usar. Precisa de um arquivo separado por TAB com pelo menos "
              "views e gancho.", file=sys.stderr)
        sys.exit(2)
    formulas = load_formulas(args.hooks)
    a = analyse(rows, formulas)
    if not formulas:
        print("aviso: não achei o hooks.json, as fórmulas ficaram sem nome. Passe --hooks.", file=sys.stderr)
    if score_hook is None:
        print("aviso: não consegui carregar o hookscore.py, fiquei sem a nota dos ganchos.", file=sys.stderr)
    if a["sem_mediana"]:
        print(f"aviso: {plural(a['sem_mediana'], 'Reels', 'Reels')} sem mediana. O múltiplo deles é sobre "
              "os seguidores e não dá pra comparar com o resto: anote a mediana dessas contas.",
              file=sys.stderr)

    if args.json:
        print(json.dumps(a, indent=2, ensure_ascii=False))
    else:
        render(a)
    if args.out:
        path = os.path.expanduser(args.out)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path, "w", encoding="utf-8").write(to_markdown(a))
        print(f"gravei {path}", file=sys.stderr)


if __name__ == "__main__":
    main()
