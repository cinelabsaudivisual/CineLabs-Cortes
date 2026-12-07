#!/usr/bin/env python3
"""CineLabs-Cortes: de um video longo para N cortes verticais (>=12) com legenda revisada.

Subcomandos (rodar com o python do .venv da ferramenta (iniciar.py cria e usa)):
  transcribe  <video> --proj P [--glossario G] [--limit S]
  candidates  --proj P                      gera candidatos e pre-nota mecanica
  select      --proj P                      junta scores.json (notas do Claude) e escolhe os N melhores
  review      --proj P                      gera revisao.html/json (linhas estilo CapCut) dos cortes escolhidos
  apply       --proj P --edits E.json [--approve]
  render      <video> --proj P --id N       reenquadra + legenda + audio + verificacao (exige revisao aprovada)
  verify      <arquivo.mp4> [--palavras W.json]   resolucao, loudness; com --palavras mede a legenda contra a safe zone
"""
import argparse, json, os, re, subprocess, sys, time, shutil, html
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
R = json.load(open(HERE / "regras.json"))
if os.environ.get("CORTES_MIN"): R["cortes"]["minimo_por_video"] = int(os.environ["CORTES_MIN"])   # so para teste em video curto (interface, campo avancado)
WHISPER_MODEL = Path.home() / ".cache/whisper/ggml-small.bin"
CAPTIONS = HERE / "motor-legendas"  # copia propria do motor generico de legendas (MIT); a skill original nao e alterada
sys.path.insert(0, str(Path(__file__).resolve().parent)); import caminhos


FONTE_LEG = None   # fonte da legenda (so edicao limpa); None = fonte propria do estilo


def accent_hex(pid):
    """Cor de acento de um preset da paleta da CineLabs (so leitura)."""
    caminhos.usar_vendor()
    from vtool import paleta
    return paleta.resolver(pid)[0]["acentos"][0]


def sh(cmd, **kw):
    return subprocess.run(cmd, check=True, **kw)


def jload(p):
    return json.load(open(p))


def jsave(p, o):
    json.dump(o, open(p, "w"), ensure_ascii=False, indent=1)


def proj(a):
    p = Path(a.proj).resolve()   # absoluto: o render.js roda em outra pasta
    p.mkdir(parents=True, exist_ok=True)
    return p


# ---------------------------------------------------------------- transcribe
def cmd_transcribe(a):
    p = proj(a)
    wav = p / "audio.wav"
    t = ["-t", str(a.limit)] if a.limit else []
    sh(["ffmpeg", "-v", "error", "-y", *t, "-i", a.video, "-vn", "-ac", "1", "-ar", "16000", str(wav)])
    prompt = "Transcricao em portugues do Brasil."
    if a.glossario:
        prompt += " Termos: " + ", ".join(l.strip().split("|")[-1] for l in open(a.glossario) if l.strip() and not l.startswith("#"))
    t0 = time.time()
    sh(["whisper-cli", "-m", str(WHISPER_MODEL), "-l", "pt", "-f", str(wav), "-ml", "1", "-sow", "-ojf",
        "-of", str(p / "whisper"), "-np", "--prompt", prompt], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    words = []
    for x in jload(p / "whisper.json")["transcription"]:
        w = x["text"].strip()
        if not w or w.startswith("["):
            continue
        toks = [tk["p"] for tk in x.get("tokens", []) if "p" in tk and not tk["text"].startswith("[")]
        words.append({"w": w, "s": x["offsets"]["from"] / 1000, "e": x["offsets"]["to"] / 1000,
                      "p": round(min(toks), 3) if toks else None})
    jsave(p / "words_all.json", words)
    print(f"{len(words)} palavras; fim {words[-1]['e']:.0f}s; {time.time() - t0:.0f}s de transcricao")


# ---------------------------------------------------------------- candidates
HOOK = re.compile(r"\b(voc[eê]|nunca|sempre|erro|mito|segredo|verdade|ningu[eé]m|por que|porque|o que|como|cuidado|aten[cç][aã]o|olha s[oó]|imagina)\b", re.I)
MERCHAN = re.compile(r"\b(merchan|patroc|inscreva|se inscreva|compartilhe|volta(mos)? j[aá]|um minuto|intervalo)\b", re.I)


def windows(w, lo, hi, gap):
    """Para cada inicio de frase, TODOS os fins de frase entre lo e hi s (duracao flexivel; hi e teto)."""
    cut = [-1] + [i for i in range(len(w) - 1) if w[i]["w"][-1] in ".?!"]
    cands = []
    for a in range(len(cut)):
        i = cut[a] + 1
        fins = []
        for b in range(a + 1, len(cut)):
            j = cut[b]
            d = w[j]["e"] - w[i]["s"]
            if d > hi:
                break
            if d >= lo:
                fins.append((j, d))
        if fins:
            cands.append((i, fins))
    return cands


def prescore(txt, dur):
    first = txt[:140]
    s = 50
    s += 12 if HOOK.search(first) else 0
    s += 8 if "?" in first else 0
    s += 5 if re.search(r"\d", first) else 0
    s -= 12 if re.match(r"^(sim|ent[aã]o|n[eé]|ah|ok)\b[.,]?", txt, re.I) else 0
    s -= 25 if MERCHAN.search(txt) else 0
    s += 6 if txt.rstrip()[-1] in ".?!" else -10
    s += min(8, len(re.findall(r"\?", txt)) * 2)
    return max(0, min(100, s))


def cmd_candidates(a):
    p = proj(a)
    w = jload(p / "words_all.json")
    total = w[-1]["e"]
    need = R["cortes"]["minimo_por_video"]
    steps = [(*R["cortes"]["duracao_alvo_s"], R["cortes"]["espaco_minimo_entre_cortes_s"]),
             (*R["cortes"]["duracao_relaxada_s"], 10)]
    out = []
    for lo, hi, gap in steps:
        out, last = [], -99
        alvo = R["cortes"]["duracao_padrao_s"]
        for i, fins in windows(w, lo, hi, gap):
            if w[i]["s"] >= last + gap:
                j, d = min(fins, key=lambda f: abs(f[1] - alvo))      # padrao: fim mais proximo de 45 s; o Claude pode escolher outro
                txt = " ".join(x["w"] for x in w[i:j + 1])
                out.append({"id": len(out), "i": i, "j": j, "s": round(w[i]["s"], 2), "e": round(w[j]["e"], 2),
                            "dur": round(d, 1), "pre": prescore(txt, d), "text": txt,
                            "fins": [{"j": jj, "dur": round(dd, 1), "fim_texto": " ".join(x["w"] for x in w[max(i, jj - 5):jj + 1])} for jj, dd in fins]})
                last = w[j]["e"]
        print(f"janela {lo}-{hi}s: {len(out)} candidatos")
        if len(out) >= need * 1.5:
            break
    jsave(p / "candidates.json", out)
    with open(p / "candidates.md", "w") as f:
        for c in out:
            f.write(f"## {c['id']} | {c['s']:.0f}s | {c['dur']}s | pre {c['pre']}\nFINS POSSIVEIS (dur_alvo em scores.json escolhe): " + "; ".join(f"{x['dur']}s ...{x['fim_texto'][-45:]}" for x in c["fins"]) + f"\n{c['text']}\n\n")
    print(f"{len(out)} candidatos em candidates.md (video de {total / 60:.0f} min). Proximo passo: ler e gravar scores.json {{id: {{nota, motivo}}}}")
    if len(out) < need:
        print(f"AVISO: so {len(out)} candidatos, abaixo do minimo de {need}. Relaxar regras.json ou revisar o video.")


def _snap(p, w, i, j, sil):
    """Inicio no ataque da voz depois de uma pausa e fim no respiro (ou no minimo de energia): corte nunca no meio da fala."""
    import numpy as np
    ef = p / "energia.npy"; en = np.load(ef) if ef.exists() else None
    thr_ = max(float(np.percentile(en, 99)) * 0.04, 50.0) if en is not None else 0
    def vale(t0, t1, frouxo=False):   # ponto de menor energia (60 ms) entre t0 e t1, se for silencio de verdade
        a0, b0 = int(t0 * 100), int(t1 * 100)
        if en is None or b0 - a0 < 7: return None
        m = np.convolve(en[a0:b0], np.ones(6) / 6, "valid"); k0 = int(np.argmin(m))
        return (a0 + k0) / 100 + 0.03 if (frouxo or m[k0] < 0.35 * thr_) else None
    s0 = w[i]["s"]
    voz = float(np.percentile(en, 90)) if en is not None else 0
    def voz_ini(t): return float(en[int(t * 100):int(t * 100) + 8].mean()) / voz * 100   # mesma medida que a checagem de bordas (80 ms)
    on = [b for (_, b) in sil if s0 - 0.30 <= b <= s0 + 0.15]
    ini = (min(on, key=lambda b: abs(b - s0)) - 0.12) if on else s0 - 0.10
    if en is not None and voz_ini(ini) >= 12:   # T56: a energia da FONTE prevê o inicio do render (83% na fonte = 100% medido); busca o ponto silencioso mais perto da palavra
        bons = [t / 100 for t in range(int((s0 - 0.60) * 100), int((s0 - 0.08) * 100)) if t > 0 and voz_ini(t / 100) < 12]
        if bons: ini = max(bons)
        else:
            v = vale(max(s0 - 0.50, w[i - 1]["e"] - 0.05 if i else 0), s0 + 0.03, frouxo=True); ini = v if v is not None else ini
    e0 = w[j]["e"]; nxt = [(x, y) for (x, y) in sil if e0 - 0.15 <= x <= e0 + 0.90]
    if nxt:
        x, y = nxt[0]; return ini, max(x, min(x + min(0.40, (y - x) / 2), y - 0.25)), True   # o render soma 0,2 s no fim: nao pode alcancar a proxima voz
    v = vale(e0 - 0.05, e0 + 0.70)
    return (ini, v, True) if v is not None else (ini, e0 + 0.05, False)


def cmd_select(a):
    p = proj(a)
    c = jload(p / "candidates.json")
    sc = jload(p / "scores.json")
    need = R["cortes"]["minimo_por_video"]
    for x in c:
        s = sc.get(str(x["id"]))
        x["nota"] = s["nota"] if s else None
        x["motivo"] = s["motivo"] if s else "sem nota do Claude: usando pre-nota mecanica"
        x["rank"] = x["nota"] if s else x["pre"] - 10
        if s and x.get("fins") and ("dur_alvo" in s or "fim_j" in s):   # o Claude escolheu o fim: duracao vem do conteudo
            f = next((f for f in x["fins"] if f["j"] == s["fim_j"]), None) if "fim_j" in s else min(x["fins"], key=lambda f: abs(f["dur"] - s["dur_alvo"]))
            if f:
                wl = jload(p / "words_all.json"); x["j"], x["dur"], x["e"] = f["j"], f["dur"], round(wl[f["j"]]["e"], 2)
                x["text"] = " ".join(t["w"] for t in wl[x["i"]:f["j"] + 1])
    c.sort(key=lambda x: -x["rank"])
    n = max(need, a.n or need)
    chosen = []
    if not (p / "respiros.json").exists() and (p / "video.mp4").exists():
        cmd_respiros(argparse.Namespace(proj=a.proj, video=str(p / "video.mp4")))
    sil0 = jload(p / "respiros.json") if (p / "respiros.json").exists() else None
    wl0 = jload(p / "words_all.json")
    for x in c:   # sem sobreposicao entre cortes escolhidos (as duracoes variam, entao confere de verdade)
        if all(x["e"] + 5 <= y["s"] or y["e"] + 5 <= x["s"] for y in chosen):
            chosen.append(x)
        if len(chosen) >= n:
            break
    if len(chosen) < need:
        sys.exit(f"ERRO: {len(chosen)} cortes < minimo {need}")
    chosen.sort(key=lambda x: x["s"])
    if not (p / "respiros.json").exists() and (p / "video.mp4").exists():
        cmd_respiros(argparse.Namespace(proj=a.proj, video=str(p / "video.mp4")))
    if (p / "respiros.json").exists():
        sil, wl = jload(p / "respiros.json"), jload(p / "words_all.json")
        for x in chosen:
            ini, fim, resp = _snap(p, wl, x["i"], x["j"], sil)
            x["s"], x["e"], x["dur"], x["respiro"] = round(ini, 2), round(fim, 2), round(fim - ini, 1), resp
            import numpy as np; en_ = np.load(p / "energia.npy"); x["abre_sem_pausa"] = bool(float(en_[int(ini * 100):int(ini * 100) + 8].mean()) / float(np.percentile(en_, 90)) * 100 >= 15)   # previsao do inicio do render
            if not resp: print(f"AVISO #{x['id']}: sem respiro perto do fim")
    jsave(p / "selecionados.json", chosen)
    for x in sorted(chosen, key=lambda x: -x["rank"]):
        print(f"#{x['id']:>2} nota {x['rank']:>3} {x['s']:>6.0f}s {x['dur']}s | {x['motivo'][:90]}")
    print(f"{len(chosen)} cortes selecionados")


# ---------------------------------------------------------------- legendas / revisao
def lines_of(words):
    """Agrupa palavras em linhas estilo CapCut (<=4 palavras, <=20 letras), quebrando em pontuacao."""
    cfg = R["legendas"]["linhas_estilo_capcut"]
    out, cur = [], []
    for k, x in enumerate(words):
        cur.append(k)
        letters = sum(len(words[i]["w"]) for i in cur) + len(cur) - 1
        end = (x["w"][-1] in ".?!,;" and len(cur) >= 2) or len(cur) >= cfg["max_palavras"] or letters >= cfg["max_letras"]
        if end:
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out


def load_glossary(path):
    g = {}
    if path and Path(path).exists():
        for l in open(path):
            if l.strip() and not l.startswith("#") and "|" in l:
                bad, good = l.strip().split("|", 1)
                g[bad.lower()] = good
    return g


def flags_for(words, idxs, gl):
    f = []
    for i in idxs:
        w, wn = words[i], re.sub(r"[^\wÀ-ú-]", "", words[i]["w"]).lower()
        if wn in gl:
            f.append(f"glossario: '{words[i]['w']}' -> '{gl[wn]}'")
        if w.get("p") is not None and w["p"] < 0.45:
            f.append(f"baixa confianca do reconhecimento em '{w['w']}'")
        if i > 0 and wn and wn == re.sub(r"[^\wÀ-ú-]", "", words[i - 1]["w"]).lower():
            f.append(f"palavra repetida '{w['w']}'")
        if re.search(r"[A-ZÀ-Ú]", w["w"][1:]):
            f.append(f"maiuscula no meio de '{w['w']}'")
    return f


def clip_words(p, c):
    w = jload(p / "words_all.json")[c["i"]:c["j"] + 1]
    t0 = w[0]["s"]
    return [{"w": x["w"], "s": round(x["s"] - t0, 2), "e": round(x["e"] - t0, 2), "p": x.get("p")} for x in w]


def cmd_review(a):
    p = proj(a)
    sel = jload(p / "selecionados.json")
    gl = load_glossary(a.glossario)
    data = []
    for c in sel:
        ws = clip_words(p, c)
        fl_gloss = {}
        for k, x in enumerate(ws):
            key = re.sub(r"[^\wÀ-ú-]", "", x["w"]).lower()
            if key in gl:
                fl_gloss[k] = f"corrigido pelo glossario: '{x['w']}' -> '{gl[key]}'"
                x["w"] = gl[key] + re.sub(r"^[\wÀ-ú-]+", "", x["w"])
        ls = lines_of(ws)
        data.append({"id": c["id"], "s": c["s"], "dur": c["dur"], "linhas": [
            {"n": n, "t": round(ws[l[0]]["s"], 2), "texto": " ".join(ws[i]["w"] for i in l), "flags": flags_for(ws, l, {}) + [fl_gloss[i] for i in l if i in fl_gloss]}
            for n, l in enumerate(ls)]})
    jsave(p / "revisao.json", data)
    rows = []
    for d in data:
        rows.append(f"<h2>Corte #{d['id']} · {d['s']:.0f}s · {d['dur']}s</h2><table>")
        for l in d["linhas"]:
            cls = "dv" if l["flags"] else ""
            rows.append(f"<tr class='{cls}'><td>{l['t']:.1f}s</td><td><input data-c='{d['id']}' data-n='{l['n']}' value=\"{html.escape(l['texto'], quote=True)}\"></td><td class='fl'>{html.escape('; '.join(l['flags']))}</td></tr>")
        rows.append("</table>")
    page = ("<!doctype html><meta charset=utf-8><title>Revisao de legendas</title><style>body{font:15px system-ui;background:#111;color:#eee;max-width:900px;margin:24px auto}"
            "input{width:100%;background:#1c1c1c;color:#fff;border:1px solid #333;padding:6px;font-size:16px}td{padding:2px 6px}.dv input{border-color:#e0a030}.fl{color:#e0a030;font-size:12px;width:34%}"
            "button{background:#e0a030;border:0;padding:10px 18px;font-weight:700;margin:16px 0}</style><h1>Revisao de legendas</h1>"
            "<p>Cada linha e uma legenda na tela. Linhas em laranja tem duvida. Corrija ortografia, acentos, pontuacao e nomes. Nao mude a ordem das palavras alem do necessario.</p>"
            + "".join(rows) + "<button onclick='dl()'>Baixar edits.json</button><script>function dl(){const o={};document.querySelectorAll('input').forEach(i=>{(o[i.dataset.c]=o[i.dataset.c]||{})[i.dataset.n]=i.value});"
            "const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(o)],{type:'application/json'}));a.download='edits.json';a.click()}</script>")
    (p / "revisao.html").write_text(page)
    n_dv = sum(1 for d in data for l in d["linhas"] if l["flags"])
    print(f"revisao.html e revisao.json: {len(data)} cortes, {sum(len(d['linhas']) for d in data)} linhas, {n_dv} com duvida")


def cmd_apply(a):
    p = proj(a)
    rev = jload(p / "revisao.json")
    ed = jload(a.edits)
    changed = 0
    for d in rev:
        e = ed.get(str(d["id"]), {})
        for l in d["linhas"]:
            new = e.get(str(l["n"]))
            if new is not None and new.strip() != l["texto"]:
                l["texto"] = new.strip()
                changed += 1
        d["linhas"] = d["linhas"]
    jsave(p / "revisao.json", rev)
    if a.approve:
        ap = jload(p / "aprovados.json") if (p / "aprovados.json").exists() else {}
        for i in (a.ids or [d["id"] for d in rev]):
            ap[str(i)] = time.strftime("%Y-%m-%d %H:%M:%S")
        jsave(p / "aprovados.json", ap)
    print(f"{changed} linhas alteradas; aprovados={a.ids if a.approve else 'nenhum'}")


def words_from_review(p, c):
    """Reconstroi words.json do corte a partir das linhas revisadas, preservando tempos por linha."""
    ws = clip_words(p, c)
    ls = lines_of(ws)
    rev = next(d for d in jload(p / "revisao.json") if d["id"] == c["id"])
    out = []
    for l, rl in zip(ls, rev["linhas"]):
        t0, t1 = ws[l[0]]["s"], ws[l[-1]]["e"]
        new = rl["texto"].split()
        if not new:
            continue
        step = (t1 - t0) / len(new)
        part = [{"w": x, "s": round(t0 + k * step, 2), "e": round(t0 + (k + 1) * step, 2)} for k, x in enumerate(new)]
        if len(new) == len(l):  # mesma contagem: mantem o tempo real de cada palavra
            for k, i in enumerate(l):
                part[k]["s"], part[k]["e"] = ws[i]["s"], ws[i]["e"]
        else:  # palavras inseridas/removidas: as que ficaram mantem o tempo real; as novas se distribuem entre as vizinhas
            import difflib
            nz = lambda w: re.sub(r"[^\wÀ-ú]", "", w).lower()
            ant = [ws[i] for i in l]
            sm = difflib.SequenceMatcher(None, [nz(x["w"]) for x in ant], [nz(x) for x in new], autojunk=False)
            for tag, i1, i2, j1, j2 in sm.get_opcodes():
                if tag == "equal":
                    for d in range(i2 - i1): part[j1 + d]["s"], part[j1 + d]["e"] = ant[i1 + d]["s"], ant[i1 + d]["e"]
                elif j2 > j1:
                    a0 = ant[i1 - 1]["e"] if i1 > 0 else t0
                    b0 = ant[i2]["s"] if i2 < len(ant) else t1
                    if i2 > i1: a0, b0 = ant[i1]["s"], ant[i2 - 1]["e"]
                    st = (b0 - a0) / (j2 - j1)
                    for d in range(j2 - j1): part[j1 + d]["s"], part[j1 + d]["e"] = round(a0 + d * st, 2), round(a0 + (d + 1) * st, 2)
        for k, x in enumerate(part):  # palavra inserida nao pode ficar com duracao zero: empresta tempo da vizinha seguinte (ou da anterior)
            if x["e"] - x["s"] < 0.12:
                d = 0.15
                if k + 1 < len(part) and part[k + 1]["e"] - part[k + 1]["s"] > 2 * d:
                    x["e"] = round(x["s"] + d, 2); part[k + 1]["s"] = x["e"]
                elif k > 0 and part[k - 1]["e"] - part[k - 1]["s"] > 2 * d:
                    x["s"] = round(x["e"] - d, 2); part[k - 1]["e"] = x["s"]
        cand = [x for x in part if len(re.sub(r"\W", "", x["w"])) >= 6]
        if cand and len(out) // 4 % 2 == 0:
            max(cand, key=lambda x: len(x["w"]))["k"] = True
        part[-1]["br"] = True
        out += part
    return out


# ---------------------------------------------------------------- render
def frame_bbox(img_a, img_b, thr=40):
    import numpy as np, cv2
    A, B = cv2.imread(img_a), cv2.imread(img_b)
    d = (abs(A.astype(int) - B.astype(int)).max(axis=2) > thr)
    rows = np.where(d.sum(axis=1) > 6)[0]
    cols = np.where(d.sum(axis=0) > 6)[0]
    if not len(rows):
        return None
    return int(cols.min()), int(rows.min()), int(cols.max()), int(rows.max())


def check_safe(clip_v, words_json, prof="universal", n=8, estilo=None, hl=None, tam=None):
    z = R["safe_zones"]["universal"] if prof == "universal" else R["safe_zones"]["perfis"][prof]
    W, H = R["resolucao"]["saida_vertical"]
    vw, vh = [int(x) for x in subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0:s=x", clip_v]).decode().strip().split("x")]
    kx, ky = vw / W, vh / H   # zona definida em 1080x1920; escala se a saida for nativa
    box = (z["esquerda"] * kx, z["topo"] * ky, (W - z["direita"]) * kx, (H - z["base"]) * ky)
    ws = jload(words_json)
    lines, cur = [], []
    for x in ws:
        cur.append(x)
        if x.get("br"):
            lines.append(cur[0]["s"] + 0.05); cur = []
    ts = [lines[int(k * (len(lines) - 1) / max(1, n - 1))] for k in range(n)]
    env = dict(os.environ, **caminhos.chrome_env())
    bad, rows = 0, []
    tmp = Path(clip_v).parent / "_safe"
    tmp.mkdir(exist_ok=True)
    for t in ts:
        stills = ["--still", f"{t:.2f}"]
        sh(["node", "scripts/render.js", clip_v, words_json, estilo or R["legendas"]["estilo_padrao"], "--y", str(R["legendas"]["y_percentual_centro"]), *(["--hl", hl] if hl else []), *(["--size", str(tam)] if tam else []), *(["--font", FONTE_LEG] if FONTE_LEG else []), *stills],
           cwd=CAPTIONS, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        still = next(Path(clip_v).parent.glob(f"{Path(clip_v).stem}_*_still_{t:.2f}s.png"), None) or next(Path(clip_v).parent.glob(f"{Path(clip_v).stem}_*_still_{int(t)}s.png"), None) or next(Path(clip_v).parent.glob(f"{Path(clip_v).stem}_*_still_{t:.1f}s.png"), None)
        if not still:
            continue
        plain = tmp / f"p{t:.2f}.png"
        sh(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", clip_v, "-frames:v", "1", str(plain)])
        bb = frame_bbox(str(plain), str(still))
        if bb:
            ok = bb[0] >= box[0] and bb[1] >= box[1] and bb[2] <= box[2] and bb[3] <= box[3]
            bad += (not ok)
            rows.append((t, bb, ok))
        still.unlink()
    shutil.rmtree(tmp, ignore_errors=True)
    return box, rows, bad


def _caminho_fonte(f):
    """Aceita nome ('Anton', 'Archivo Black', 'Antonio Bold') ou caminho .ttf; o enfase.py precisa do caminho."""
    if str(f).lower().endswith((".ttf", ".otf")): return f
    nome = str(f).replace(" ", "")
    for d in ("/Library/Fonts", str(Path.home() / "Library/Fonts")):
        for cand in (f"{nome}-Regular.ttf", f"{nome}.ttf", f"{str(f).split()[0]}-{str(f).split()[-1]}.ttf"):
            if (Path(d) / cand).exists(): return str(Path(d) / cand)
    sys.exit(f"fonte '{f}' nao encontrada em /Library/Fonts; informe o caminho do .ttf")


def cmd_briefing(a):
    """Grava as respostas OBRIGATORIAS do usuario (paleta, tipo de legenda, edicao, fonte). Sem isso o render nao roda."""
    p = proj(a)
    if a.legenda not in R["legendas"]["tamanho_seguro"] and not a.forcar:
        sys.exit(f"legenda '{a.legenda}' nao liberada na safe zone. Liberadas: {', '.join(R['legendas']['tamanho_seguro'])}")
    if not (a.paleta or a.cor):
        sys.exit("informe --paleta (preset CineLabs) ou --cor (#hex do cliente)")
    cor = a.cor or accent_hex(a.paleta)
    b = {"respondido_em": time.strftime("%Y-%m-%d %H:%M:%S"), "origem": "resposta do usuario", "paleta": a.paleta, "cor": cor,
         "legenda": a.legenda, "edicao": a.edicao, "fonte_destaque": _caminho_fonte(a.fonte or R["enfase"]["fonte"]), "cliente": a.cliente}
    jsave(p / "briefing.json", b)
    print("briefing gravado:", json.dumps(b, ensure_ascii=False))


def tempos_dtw(words, audio_mp4, vies=0.15, tol=0.35):
    """Alinha as palavras REVISADAS aos tempos do Whisper por DTW (atencao cruzada), bem mais precisos que o timestamp comum.
    t_dtw marca o centro/fim do token: medido contra o ataque da voz ha vies de +0,15 s, descontado aqui. Devolve quantas palavras casaram."""
    import difflib, unicodedata
    wav = Path(audio_mp4).with_suffix(".dtw.wav")
    sh(["ffmpeg", "-v", "error", "-y", "-i", str(audio_mp4), "-ac", "1", "-ar", "16000", str(wav)])
    base = wav.with_suffix("")
    sh(["whisper-cli", "-m", str(WHISPER_MODEL), "-l", "pt", "-f", str(wav), "-ojf", "-of", str(base), "--dtw", "small", "-nfa", "-np"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    wav.unlink(missing_ok=True)
    jf = Path(str(base) + ".json")
    toks = [t for seg in jload(jf)["transcription"] for t in seg["tokens"] if t["text"].strip() and not t["text"].startswith("[") and t.get("t_dtw", -1) >= 0]
    jf.unlink(missing_ok=True)
    dw = []                                       # palavras do Whisper: texto e inicio (token que abre a palavra)
    for t in toks:
        if t["text"].startswith(" ") or not dw:
            dw.append({"w": t["text"].strip(), "s": t["t_dtw"] / 100 - vies})
        else:
            dw[-1]["w"] += t["text"]
    norm = lambda x: re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFD", x.lower()).encode("ascii", "ignore").decode())
    A = [norm(x["w"]) for x in words]; B = [norm(x["w"]) for x in dw]
    n = 0
    for blk in difflib.SequenceMatcher(None, A, B, autojunk=False).get_matching_blocks():
        for k in range(blk.size):
            t_ = max(0.0, dw[blk.b + k]["s"])
            if abs(t_ - words[blk.a + k]["s"]) <= tol:      # DTW que foge >0,35 s do tempo do Whisper e alinhamento falho (palavras amontoadas no inicio do corte): vale o tempo bruto
                words[blk.a + k]["_t"] = t_; n += 1
    ult = None            # sanidade (T49): ordem crescente e nada amontoado (3+ palavras em 0,35 s = alinhamento falho)
    for x in words:
        if "_t" not in x: continue
        if ult is not None and x["_t"] < ult + 0.06: x.pop("_t"); n -= 1
        else: ult = x["_t"]
    ms = [x for x in words if "_t" in x]
    for k in range(len(ms) - 2):
        if "_t" in ms[k] and ms[k + 2]["_t"] - ms[k]["_t"] < 0.35:
            for x in ms[k:k + 3]:
                if "_t" in x: x.pop("_t"); n -= 1
    return n


def ajustar_tempos(words, audio_mp4, lead=0.06, janela=0.12, tol=0.35, segmentos=None):
    """Sincronia da legenda com a fala: (1) tempo por DTW do Whisper (palavras que casam com o texto revisado); as demais
    ficam entre as vizinhas; (2) puxa ao ataque real da voz se houver um a menos de `janela` s; (3) antecipa `lead` s
    (legenda adiantada passa, atrasada incomoda). Mantem ordem crescente."""
    import wave, numpy as np
    if segmentos:   # corte montado: alinha CADA trecho em separado (comeca numa pausa), com 0,3 s de silencio na frente
        casadas = 0
        for k, g in enumerate(segmentos):
            off, d = g["off"], g["e"] - g["s"]
            sub = [x for x in words if off - 0.01 <= (x["s"] + x["e"]) / 2 <= off + d + 0.01]
            if not sub: continue
            for x in sub: x["_s0"] = x["s"]; x["s"] = x["s"] - off + 0.3
            ch = Path(audio_mp4).with_name(f"_seg{k}.m4a")
            sh(["ffmpeg", "-v", "error", "-y", "-ss", str(off), "-t", str(d), "-i", str(audio_mp4), "-vn", "-af", "adelay=300:all=1", str(ch)])
            casadas += tempos_dtw(sub, ch, tol=1.8); ch.unlink(missing_ok=True)
            for x in sub:
                x["s"] = x.pop("_s0")
                if "_t" in x: x["_t"] = x["_t"] - 0.3 + off
    else:
        casadas = tempos_dtw(words, audio_mp4, tol=tol)
    idx = [i for i, x in enumerate(words) if "_t" in x]
    if idx:
        # tempo ABSOLUTO do audio (T49): palavras sem DTW ficam entre as ancoras, proporcionais ao tamanho; nada depende do tempo bruto
        cum = np.cumsum([0] + [len(re.sub(r"\W", "", x["w"])) + 1 for x in words]); pos = [cum[i] for i in idx]; tt = [words[i]["_t"] for i in idx]
        for i, x in enumerate(words):
            if "_t" in x: x["s"] = round(float(x["_t"]), 2)
            elif i < idx[0]: x["s"] = round(tt[0] - (pos[0] - cum[i]) * 0.065, 2)
            elif i > idx[-1]: x["s"] = round(tt[-1] + (cum[i] - pos[-1]) * 0.065, 2)
            else: x["s"] = round(float(np.interp(cum[i], pos, tt)), 2)
    for x in words:
        x.pop("_t", None)
    tmp = Path(audio_mp4).with_suffix(".sync.wav")
    sh(["ffmpeg", "-v", "error", "-y", "-i", str(audio_mp4), "-ac", "1", "-ar", "16000", str(tmp)])
    w = wave.open(str(tmp)); x_ = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(float); sr = w.getframerate(); w.close(); tmp.unlink()
    h = int(sr * 0.01); n = len(x_) // h
    e = np.sqrt((x_[:n * h].reshape(n, h) ** 2).mean(1)); e = np.convolve(e, np.ones(3) / 3, "same"); thr = max(e.max() * 0.04, 50)
    on = [k / 100 for k in range(15, n) if e[k] > thr and (e[k - 15:k] < thr).all()]
    snapped = 0
    for wd in words:
        near = [o for o in on if abs(o - wd["s"]) <= janela]
        if near:
            wd["s"] = round(min(near, key=lambda o: abs(o - wd["s"])), 2); snapped += 1
    prev = 0.0
    for k, wd in enumerate(words):
        wd["s"] = round(max(prev, wd["s"] - lead), 2); prev = wd["s"]
    for k, wd in enumerate(words):                      # fim = inicio da proxima palavra (ou duracao original)
        nxt = words[k + 1]["s"] if k + 1 < len(words) else wd["s"] + 0.4
        wd["e"] = round(max(wd["s"] + 0.05, min(nxt, wd["s"] + 1.2)), 2)
    print(f"sincronia: {casadas}/{len(words)} palavras com tempo DTW, {snapped} ajustadas ao ataque da voz, antecipacao {lead:.2f}s")
    return words


def _escolher_destaques(out, vfile, wj, fonte, paleta_args, dur):
    """Escolhe os destaques MEDINDO antes de renderizar. pool.json = palavras por prioridade (todas as ocorrencias entram como candidatas).
    O tempo vem de words.json (os MESMOS tempos da legenda, ja sincronizados). Testa o encaixe (enfase --so-medir) e fica com 5 a 8,
    espacadas >= espaco_min_s, uma delas nos primeiros 3 s. Grava destaques.json e devolve a contagem."""
    cfg = R["enfase"]; pool = jload(out / "pool.json"); words = jload(wj)
    dur_d = cfg.get("duracao_s", 1.5); esp = cfg.get("espaco_min_s", 3.2)
    cand = []
    reforco = False
    if isinstance(pool, dict):
        esp = pool.get("espaco", esp); reforco = pool.get("reforco", False); pool = pool["palavras"]   # reforco generico so se o pool.json pedir
    n_base = len(pool); vistos = {_norm(x) for x in pool}
    for x in (words if reforco else []):                      # reforco (prioridade >= 100): so entra se as palavras escolhidas por sentido nao bastarem
        n_ = _norm(x["w"])
        if len(n_) >= 6 and n_ not in vistos:
            pool = pool + [re.sub(r"[^\wÀ-ú]", "", x["w"]).lower()]; vistos.add(n_)
    for pr, item in enumerate(pool):
        alvo = _norm(item)
        for k, x in enumerate(words):
            if _norm(x["w"]) == alvo:
                txt = re.sub(r"[^\wÀ-ú]", "", x["w"]).upper()
                if x["s"] + dur_d < dur - 0.4:
                    cand.append({"texto": txt, "de": round(x["s"], 2), "ate": round(x["s"] + dur_d, 2), "prio": pr if pr < n_base else 100 + pr})
    jsave(out / "candidatos.json", cand)
    sh([sys.executable, str(HERE / "scripts/enfase.py"), str(vfile), str(out / "alfa.mp4"), str(wj), str(out / "candidatos.json"), str(out / "medir.mp4"),
        "--so-medir", "--log", str(out / "medir.json"), "--cortes", str(out / "reenquadro.json"), "--fonte", fonte] + paleta_args, stdout=subprocess.DEVNULL)
    lead = cfg.get("lead_s", 0.10)
    ok = jload(out / "medir.json")["destaques"]
    fit = sorted(({"texto": d["texto"], "de": round(d["de"] + lead, 2), "ate": round(d["ate"] + lead, 2), "prio": d["prio"]} for d in ok), key=lambda d: (d["prio"], d["de"]))
    fit = [d for d in fit if len(d["texto"]) >= 5]       # palavra curta demais vira bloco gigante
    fit.sort(key=lambda d: d["de"])
    gap_rep = [1e9]   # a mesma palavra NAO repete no corte (T46); so se faltar para 5, libera repeticao a 10 s ou mais
    def melhor(inicio):
        """maior conjunto espacado (>= esp) comecando no candidato `inicio`; desempate pela prioridade"""
        n = len(fit); sc = [None] * n
        for i in range(n):
            if fit[i]["de"] < fit[inicio]["de"]: continue
            base = (100 - 3 * fit[i]["prio"], [i]) if i == inicio else None
            for j in range(i):
                if sc[j] is None: continue
                if fit[i]["de"] - fit[j]["de"] < esp: continue
                ch = sc[j][1]
                if any(fit[k]["texto"] == fit[i]["texto"] and abs(fit[k]["de"] - fit[i]["de"]) < gap_rep[0] for k in ch): continue
                cand_ = (sc[j][0] + 100 - 3 * fit[i]["prio"], ch + [i])
                if base is None or cand_[0] > base[0]: base = cand_
            sc[i] = base
        ok_ = [x for x in sc if x]
        return max(ok_, key=lambda x: x[0]) if ok_ else (0, [])
    fit_all = fit
    fit = [d for d in fit_all if d["prio"] < 100]
    ini3 = [i for i, d in enumerate(fit) if d["de"] - lead <= 3.2]   # o destaque APARECE (de - antecipacao) ate 3,2 s
    if ini3: mp_ = min(fit[i]["prio"] for i in ini3); ini3 = [i for i in ini3 if fit[i]["prio"] == mp_]   # o destaque do gancho e o de MAIOR importancia dos 3 s (T48)
    rs = [melhor(i) for i in (ini3 or range(len(fit)))]
    esc = []
    if rs:
        best = max(rs, key=lambda x: x[0])[1]
        esc = [fit[i] for i in best]
        if len(esc) > 8: esc = sorted(esc, key=lambda d: d["prio"])[:8]
    if len(esc) < 5:   # faltou palavra distinta: libera repetir a mesma palavra a 10 s ou mais
        gap_rep[0] = 10; rs = [melhor(i) for i in (ini3 or range(len(fit)))]
        if rs: esc = [fit[i] for i in max(rs, key=lambda x: x[0])[1]][:8]
    if len(esc) < 5 and reforco:          # palavras por sentido nao bastaram: libera o reforco (so com "reforco": true)
        fit = fit_all; ini3 = [i for i, d in enumerate(fit) if d["de"] - lead <= 3.2]
        rs = [melhor(i) for i in (ini3 or range(len(fit)))]
        if rs: esc = [fit[i] for i in max(rs, key=lambda x: x[0])[1]][:8]
        print("AVISO: destaques de reforco (palavras genericas) usados")
    esc.sort(key=lambda d: d["de"])
    jsave(out / "destaques.json", [{"texto": d["texto"], "de": d["de"], "ate": d["ate"]} for d in esc])
    print(f"destaques medidos: {len(cand)} candidatas, {len(fit)} encaixam, {len(esc)} escolhidas; primeiro em {esc[0]['de'] if esc else '-'} s")
    if len(esc) < 5: print("AVISO: MENOS DE 5 DESTAQUES ENCAIXARAM; ampliar o pool.json")
    if not esc or esc[0]["de"] - lead > 3.2: print("AVISO: nenhum destaque nos primeiros 3 s")
    return len(esc)


def cmd_render(a):
    p = proj(a)
    if not (p / "briefing.json").exists():
        sys.exit("BLOQUEADO: perguntas obrigatorias sem resposta. Pergunte ao usuario paleta, tipo de legenda, edicao e fonte e grave com o subcomando briefing.")
    B = jload(p / "briefing.json")
    a.edicao = a.edicao or (B["edicao"] if B["edicao"] in ("limpa", "destaques") else None)
    if a.edicao == "naked":
        sys.exit("naked nao usa render: rode o subcomando naked.")
    a.legenda = a.legenda or B["legenda"]; a.cor = a.cor or B["cor"]; a.fonte = B["fonte_destaque"]
    global FONTE_LEG; FONTE_LEG = a.fonte_legenda if (a.edicao == "limpa" and a.fonte_legenda in ("Anton", "Archivo Black", "Alfa Slab One", "DM Serif Display")) else None
    ap = jload(p / "aprovados.json") if (p / "aprovados.json").exists() else {}
    if R["legendas"]["revisao_gramatical_obrigatoria"] and str(a.id) not in ap:
        sys.exit(f"BLOQUEADO: legendas do corte {a.id} sem revisao aprovada. Rode review, corrija e depois apply --approve --ids {a.id}.")
    c = next(x for x in jload(p / "selecionados.json") if x["id"] == a.id)
    # resolucao da fonte
    pr = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "json", a.video]))["streams"][0]
    if min(pr["width"], pr["height"]) < R["resolucao"]["minimo_lado_curto_px"]:
        sys.exit(f"BLOQUEADO: fonte {pr['width']}x{pr['height']} abaixo de 1080p.")
    W, H = R["resolucao"]["saida_vertical"]
    out = p / f"corte_{c['id']:02d}"
    out.mkdir(exist_ok=True)
    vfile = out / "v.mp4"
    modo = R["resolucao"].get("modo", "vertical")
    if (a.edicao or R["edicao"]["padrao"]) == "destaques" and not (out / "analise.json").exists():
        sys.exit(f"BLOQUEADO: falta corte_{c['id']:02d}/analise.md (papel de cada frase, teste dos 3 s e palavras de destaque por importancia). Rode: analisar.py corte_NN/words_mont.json corte_NN --assunto ... (gera analise.json, analise.md e pool.json).")
    mont = (jload(p / "montagem.json") if (p / "montagem.json").exists() else {}).get(str(c["id"]))
    if mont:   # corte montado por trechos: a fonte e o arquivo montado, sem a folga de +0,2 s
        cmd = [sys.executable, str(HERE / "scripts/reframe.py"), mont["fonte"], "0", str(mont["dur"]), str(vfile), "--modo", modo, "--log", str(out / "reenquadro.json")]
    else:
        cmd = [sys.executable, str(HERE / "scripts/reframe.py"), a.video, str(c["s"]), str(c["dur"] + 0.2), str(vfile), "--modo", modo, "--log", str(out / "reenquadro.json")]
    if (out / "falante.json").exists():
        cmd += ["--falante", str(out / "falante.json")]
    sh(cmd)
    lg = jload(out / "reenquadro.json")
    fator = lg["fator_ampliacao"]
    if lg["max_rostos"] > 1:
        print(f"ATENCAO: {lg['max_rostos']} rostos no quadro, {lg['trocas_de_falante']} trocas de falante automaticas. Conferir e, se preciso, criar {out / 'falante.json'} e renderizar de novo.")
    wj = out / "words.json"
    jsave(wj, ajustar_tempos(jload(out / "words_mont.json") if mont else words_from_review(p, c), vfile, tol=0.25 if mont else 0.35, segmentos=mont["trechos"] if mont else None))
    base = vfile
    edicao = a.edicao or R["edicao"]["padrao"]
    estilo = a.legenda or R["legendas"]["estilo_padrao"]
    hl = a.cor or (accent_hex(a.paleta) if a.paleta else None)
    if estilo not in R["legendas"]["tipos"]:
        sys.exit(f"tipo de legenda desconhecido: {estilo}. Opcoes: {', '.join(R['legendas']['tipos'])}")
    tam = R["legendas"]["tamanho_seguro"].get(estilo)
    if tam is None and not a.forcar:
        sys.exit(f"BLOQUEADO: a legenda '{estilo}' passou da safe zone no teste (references/legendas-safezone.md). Liberados: {', '.join(R['legendas']['tamanho_seguro'])}. Use --forcar so se o usuario aceitar.")
    tam = tam or 1.0
    if (out / "tamanho.txt").exists(): tam = float((out / "tamanho.txt").read_text())   # ajuste fino por corte (safe zone)
    print(f"edicao: {edicao.upper()} | legenda: {estilo} | cor de destaque: {hl or 'padrao do estilo'}")
    if edicao == "destaques":
        MAT = str(caminhos.MATTING)   # RobustVideoMatting, preparado por ambiente.py
        t1 = time.time()
        sh(["ffmpeg", "-v", "error", "-y", "-i", str(vfile), "-vf", "scale=606:1080:flags=lanczos", "-an", str(out / "nat.mp4")])
        sh([caminhos.PY, f"{MAT}/rvm_video.py", str(out / "nat.mp4"), str(out / "nat.mov"), "--alpha", str(out / "alfa.mp4"), "--ratio", "0.5"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        (out / "nat.mov").unlink(missing_ok=True)
        base = out / "enfase.mp4"
        if (out / "pool.json").exists():
            pa = ["--paleta", B["paleta"]] if B.get("paleta") else (["--paleta", B["cor"]] if B.get("cor") else [])
            _escolher_destaques(out, vfile, wj, a.fonte, pa, mont["dur"] if mont else c["dur"])
        sh([sys.executable, str(HERE / "scripts/enfase.py"), str(vfile), str(out / "alfa.mp4"), str(wj), str(out / "destaques.json"), str(base), "--log", str(out / "enfase.json"), "--cortes", str(out / "reenquadro.json"), "--fonte", a.fonte] + (["--paleta", B["paleta"]] if B.get("paleta") else (["--paleta", B["cor"]] if B.get("cor") else [])))
        print(f"enfase (recorte da pessoa + palavra atras + zoom): {time.time() - t1:.0f}s")
        ne = len(jload(out / "enfase.json")["destaques"])
        print(f"destaques que realmente aparecem: {ne}")
        min_d = int(os.environ.get("CORTES_MIN_DESTAQUES", 5))   # excecao autorizada pelo usuario, por corte (ex.: #8 do EP07 com 4)
        if ne < min_d:
            sys.exit(f"BLOQUEADO: so {ne} destaques aparecem no corte {c['id']} (minimo {min_d}). Ampliar corte_{c['id']:02d}/pool.json e renderizar de novo.")
    final = out / f"corte_{c['id']:02d}_{edicao}.mp4"
    env = dict(os.environ, **caminhos.chrome_env())
    t0 = time.time()
    sh(["node", "scripts/render.js", str(base), str(wj), estilo, "--y", str(R["legendas"]["y_percentual_centro"]), *(["--hl", hl] if hl else []), "--size", str(tam), *(["--font", FONTE_LEG] if FONTE_LEG else []), "--out", str(out / "legendado.mp4")],
       cwd=CAPTIONS, env=env, stdout=subprocess.DEVNULL)
    sh(["ffmpeg", "-v", "error", "-y", "-i", str(out / "legendado.mp4"), "-c:v", "copy", "-af", f"loudnorm=I={R['audio']['loudness_alvo_lufs']}:TP={R['audio']['pico_max_dbfs']}:LRA=9", "-c:a", "aac", "-b:a", "192k", str(final)])
    print(f"legenda+audio: {time.time() - t0:.0f}s")
    _conferir_bordas(final)
    cmd_verify(argparse.Namespace(arquivo=str(final), palavras=str(wj), fonte_fator=fator, clip_v=str(base), legenda=estilo, hl=hl, tam=tam))


def _conferir_bordas(f):
    """Mede no ARQUIVO FINAL: voz no inicio (deve comecar em silencio) e silencio no fim (deve terminar em pausa)."""
    import numpy as np, tempfile
    w = Path(tempfile.mkdtemp()) / "b.wav"
    sh(["ffmpeg", "-v", "error", "-y", "-i", str(f), "-ac", "1", "-ar", "16000", str(w)]); e, _ = _energia(w); voz = np.percentile(e, 90)
    ini = e[:8].mean() / voz * 100; sil = int((e[-30:] < 0.10 * voz).sum() * 10); fimv = e[-5:].mean() / voz * 100
    ok = ini < 15 and sil >= 100 and fimv < 10
    print(f"bordas: inicio com {ini:.0f}% da voz; fim com {sil} ms de silencio nos ultimos 300 ms ({fimv:.0f}% da voz nos ultimos 50 ms) -> {'OK' if ok else 'REPROVADO: corte no meio da fala'}")
    return ok


def cmd_naked(a):
    """EDICAO NAKED: so o corte reenquadrado 9:16 (rastreio de rosto), sem legenda, sem destaque, sem zoom, audio original.
    Nao exige briefing nem revisao de legenda. Saida ordenada pelo ranking, para seguir para a CineLabs."""
    p = proj(a)
    sel = sorted(jload(p / "selecionados.json"), key=lambda x: -x.get("rank", x.get("nota", 0)))
    pr = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "json", a.video]))["streams"][0]
    if min(pr["width"], pr["height"]) < R["resolucao"]["minimo_lado_curto_px"]:
        sys.exit(f"BLOQUEADO: fonte {pr['width']}x{pr['height']} abaixo de 1080p.")
    out = p / "naked"
    out.mkdir(exist_ok=True)
    idx = []
    for pos, c in enumerate(sel, 1):
        if a.id and c["id"] != a.id:
            continue
        f = out / f"{pos:02d}_corte_{c['id']:02d}_nota{c.get('nota', 0)}_naked.mp4"
        cmd = [sys.executable, str(HERE / "scripts/reframe.py"), a.video, str(c["s"]), str(c["dur"] + 0.2), str(f), "--modo", R["resolucao"].get("modo", "vertical"), "--log", str(out / f"reenquadro_{c['id']:02d}.json")]
        if (p / f"corte_{c['id']:02d}" / "falante.json").exists():
            cmd += ["--falante", str(p / f"corte_{c['id']:02d}" / "falante.json")]
        sh(cmd)
        idx.append({"posicao_ranking": pos, "id": c["id"], "nota": c.get("nota"), "inicio_s": c["s"], "fim_s": c["e"], "duracao_s": c["dur"], "arquivo": f.name, "motivo": c.get("motivo")})
        print(f"naked {pos:02d}: corte {c['id']} nota {c.get('nota')} -> {f.name}")
    old = jload(out / "indice.json") if (out / "indice.json").exists() else []
    novos = {x["id"] for x in idx}
    jsave(out / "indice.json", sorted([x for x in old if x["id"] not in novos] + idx, key=lambda x: x["posicao_ranking"]))
    print("AVISO: edicao naked = recorte 9:16 ampliado 1,78x de fonte 1080p, audio original sem normalizar, sem legenda.")


def cmd_preflight(a):
    """Registra que as diretrizes foram lidas e as skills ativadas. Sem isso o processamento e recusado."""
    p = proj(a)
    need_s, need_l = {x.lower() for x in R["preflight"]["skills_obrigatorias"]}, set(R["preflight"]["leituras_obrigatorias"])
    got_s, got_l = {x.strip().lower() for x in a.skills.split(",") if x.strip()}, {x.strip() for x in a.leu.split(",") if x.strip()}
    falta = (need_s - got_s) | (need_l - got_l)
    if falta:
        sys.exit(f"BLOQUEADO: faltam skills/leituras: {', '.join(sorted(falta))}. Leia references/checklist-pre-processamento.md e ative cada skill antes.")
    for f in R["preflight"]["arquivos"]:
        if not (HERE / f).exists():
            sys.exit(f"BLOQUEADO: arquivo de diretrizes ausente: {f}")
    jsave(p / "preflight.json", {"registrado_em": time.strftime("%Y-%m-%d %H:%M:%S"), "epoch": time.time(), "skills": sorted(got_s), "leituras": sorted(got_l)})
    print("preflight registrado:", ", ".join(sorted(got_s)), "|", ", ".join(sorted(got_l)))


def exige_preflight(a):
    f = Path(a.proj) / "preflight.json"
    if not f.exists() or time.time() - jload(f)["epoch"] > R["preflight"]["validade_horas"] * 3600:
        sys.exit("BLOQUEADO: preflight ausente ou vencido (24 h). Leia references/checklist-pre-processamento.md e references/licoes-erros.md, ative as skills obrigatorias e rode o subcomando preflight.")


def cmd_revisao_html(a):
    """Tela de revisao ao estilo CapCut: video do corte + linhas editaveis, clique para ouvir cada linha, duvidas em laranja.
    NAO recria revisao.json (isso apagaria correcoes ja aprovadas): so le o estado atual."""
    p = proj(a)
    rev = jload(p / "revisao.json")
    sel = {c["id"]: c for c in jload(p / "selecionados.json")}
    sug = jload(Path(a.sugestoes)) if a.sugestoes else {}
    out = p / "revisao_tela"; out.mkdir(exist_ok=True)
    cortes = []
    for cid in a.ids:
        c = sel[cid]; d = next(x for x in rev if x["id"] == cid)
        mp4 = out / f"corte_{cid:02d}.mp4"
        sh(["ffmpeg", "-v", "error", "-y", "-ss", str(c["s"]), "-t", str(c["dur"] + 0.2), "-i", a.video, "-vf", "scale=640:-2", "-c:v", "libx264", "-crf", "28", "-preset", "veryfast",
            "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", str(mp4)])
        cortes.append({"id": cid, "dur": c["dur"], "video": f"revisao_tela/{mp4.name}", "linhas": [
            {"n": l["n"], "t": l["t"], "texto": l["texto"], "duvida": (l["flags"] or []) + ([sug[f"{cid}:{l['n']}"]["motivo"]] if f"{cid}:{l['n']}" in sug else []),
             "sugestao": sug.get(f"{cid}:{l['n']}", {}).get("sugestao", "")} for l in d["linhas"]]})
    page = TELA_REVISAO.replace("__DADOS__", json.dumps(cortes, ensure_ascii=False))
    (p / "revisao_tela.html").write_text(page)
    print(f"{p / 'revisao_tela.html'}: {len(cortes)} cortes, {sum(len(c['linhas']) for c in cortes)} linhas, {sum(1 for c in cortes for l in c['linhas'] if l['duvida'])} com duvida")


TELA_REVISAO = r"""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Revisão de legendas</title>
<style>
*{box-sizing:border-box}body{margin:0;font:15px system-ui,sans-serif;background:#0f0f10;color:#eee}
header{position:sticky;top:0;z-index:5;background:#17171a;border-bottom:1px solid #2a2a2e;padding:10px 16px;display:flex;gap:10px;align-items:center;flex-wrap:wrap}
header h1{font-size:16px;margin:0 10px 0 0}.tab{background:#222;border:1px solid #333;color:#ddd;padding:7px 14px;border-radius:8px;cursor:pointer}.tab.on{background:#e0a030;color:#111;border-color:#e0a030;font-weight:700}
button.a{background:#e0a030;color:#111;border:0;padding:8px 14px;border-radius:8px;font-weight:700;cursor:pointer}button.b{background:#222;color:#ddd;border:1px solid #444;padding:8px 14px;border-radius:8px;cursor:pointer}
main{display:grid;grid-template-columns:380px 1fr;gap:18px;padding:16px;max-width:1200px;margin:0 auto}
.vid{position:sticky;top:70px;align-self:start}video{width:100%;border-radius:10px;background:#000}
.cap{margin-top:10px;min-height:54px;padding:10px;border-radius:8px;background:#1b1b1e;font-size:20px;text-align:center}
.row{display:grid;grid-template-columns:34px 52px 1fr;gap:8px;align-items:start;padding:6px;border-radius:8px;border:1px solid transparent}
.row.act{background:#1d2a1d;border-color:#3b6b3b}.row.dv{background:#2a2113}.row.ed .tx{border-color:#4caf50}
.play{width:30px;height:30px;border-radius:50%;border:0;background:#2e2e33;color:#fff;cursor:pointer}.tm{color:#999;font-size:12px;padding-top:7px}
.tx{width:100%;background:#1c1c1f;color:#fff;border:1px solid #38383d;border-radius:6px;padding:7px;font-size:17px}
.why{color:#e0a030;font-size:12px;margin-top:3px}.sug{color:#9bd;font-size:12px;cursor:pointer;text-decoration:underline}
.ori{color:#777;font-size:12px;margin-top:2px}.cnt{color:#aaa;margin-left:auto}
@media(max-width:820px){main{grid-template-columns:1fr}.vid{position:static}}
</style>
<header><h1>Revisão de legendas</h1><span id=tabs></span><button class=b onclick=prox()>Próxima dúvida ▸</button><label><input type=checkbox id=so onchange=draw()> só dúvidas</label>
<span class=cnt id=cnt></span><button class=b onclick=copiar()>Copiar alterações</button><button class=a onclick=baixar()>Baixar edits.json</button></header>
<main><div class=vid><video id=v controls playsinline></video><div class=cap id=cap></div><p style="color:#888;font-size:12px">▶ toca só aquela linha. Clique no texto azul para aceitar a sugestão. Tudo é salvo neste navegador enquanto você edita.</p></div><div id=lista></div></main>
<script>
const D=__DADOS__;let cur=0,fim=null;const v=document.getElementById('v');
const key=(c,n)=>'rev_'+c+'_'+n;
function val(c,l){return localStorage.getItem(key(c,l.n))??l.texto}
function tabs(){document.getElementById('tabs').innerHTML=D.map((c,i)=>`<button class="tab ${i==cur?'on':''}" onclick="cur=${i};draw()">Corte ${c.id}</button>`).join(' ')}
function draw(){tabs();const c=D[cur];v.src=c.video;const so=document.getElementById('so').checked;
 document.getElementById('lista').innerHTML=c.linhas.filter(l=>!so||l.duvida.length).map(l=>{const t=val(c.id,l);return `<div class="row ${l.duvida.length?'dv':''} ${t!=l.texto?'ed':''}" id=r${l.n}>
 <button class=play onclick="tocar(${l.n})">▶</button><div class=tm>${l.t.toFixed(1)}s<br>#${l.n}</div><div>
 <input class=tx value="${t.replace(/"/g,'&quot;')}" oninput="mud(${c.id},${l.n},this)">
 ${l.duvida.length?`<div class=why>⚠ ${l.duvida.join('; ')}</div>`:''}${l.sugestao?`<div class=sug onclick="sug(${c.id},${l.n})">sugestão: ${l.sugestao}</div>`:''}
 ${t!=l.texto?`<div class=ori>original: ${l.texto}</div>`:''}</div></div>`}).join('');cont()}
function mud(c,n,el){const l=D.find(x=>x.id==c).linhas.find(x=>x.n==n);if(el.value==l.texto)localStorage.removeItem(key(c,n));else localStorage.setItem(key(c,n),el.value);el.closest('.row').classList.toggle('ed',el.value!=l.texto);cont()}
function sug(c,n){const l=D.find(x=>x.id==c).linhas.find(x=>x.n==n);localStorage.setItem(key(c,n),l.sugestao);draw()}
function tocar(n){const l=D[cur].linhas;const i=l.findIndex(x=>x.n==n);v.currentTime=l[i].t;fim=i+1<l.length?l[i+1].t:null;v.play()}
v.ontimeupdate=()=>{const l=D[cur].linhas;let a=null;for(const x of l){if(v.currentTime>=x.t-0.02)a=x}
 document.querySelectorAll('.row.act').forEach(e=>e.classList.remove('act'));if(a){const e=document.getElementById('r'+a.n);if(e)e.classList.add('act');document.getElementById('cap').textContent=val(D[cur].id,a)}
 if(fim!==null&&v.currentTime>=fim){v.pause();fim=null}}
function prox(){const l=D[cur].linhas.filter(x=>x.duvida.length);const a=document.querySelector('.row.act');let n=l.find(x=>!a||x.n>+a.id.slice(1));if(!n){n=l[0]}
 if(!n)return;document.getElementById('so').checked=false;draw();const e=document.getElementById('r'+n.n);e.scrollIntoView({block:'center'});e.querySelector('input').focus();tocar(n.n)}
function alt(){const o={};D.forEach(c=>c.linhas.forEach(l=>{const t=val(c.id,l);if(t!=l.texto)(o[c.id]=o[c.id]||{})[l.n]=t}));return o}
function cont(){let n=0;const o=alt();Object.values(o).forEach(x=>n+=Object.keys(x).length);document.getElementById('cnt').textContent=n+' linha(s) alterada(s)'}
function baixar(){const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(alt(),null,1)],{type:'application/json'}));a.download='edits.json';a.click()}
function copiar(){const o=alt();let t='';for(const c in o)for(const n in o[c])t+=c+':'+n+' → '+o[c][n]+'\\n';navigator.clipboard.writeText(t||'(nenhuma alteração)');alert(t||'Nenhuma alteração ainda.')}
draw();
</script>"""


def cmd_limpar(a):
    """Limpeza do projeto, protocolo do usuario: inventario primeiro (padrao = so simula), remove so o que se regenera.
    Preserva: json/md/html de revisao, briefing, destaques, glossarios, o video fonte e (salvo --incluir-finais) os cortes finais."""
    p = proj(a)
    alvo = []
    inter = ("nat.mp4", "nat.mov", "alfa.mp4", "enfase.mp4", "legendado.mp4", "v.mp4")
    for d in sorted(p.glob("corte_*")):
        if not d.is_dir():
            continue
        for f in d.iterdir():
            fin = f.name.startswith("corte_") and f.suffix == ".mp4"
            if f.name in inter or f.suffix in (".png", ".wav", ".log") or f.name == "_safe" or (fin and a.incluir_finais):
                alvo.append(f)
    for nome in ("naked", "previa", "previas", "revisao_tela"):
        if (p / nome).exists():
            alvo += [f for f in (p / nome).rglob("*") if f.is_file()]
    alvo += list(p.glob("render_*.log")) + list(p.glob("*.fim")) + list(p.glob("*.wav"))
    tot = sum(f.stat().st_size for f in alvo if f.is_file())
    for f in alvo[:40]:
        print(f"  {f.stat().st_size / 1e6:8.1f} MB  {f.relative_to(p)}")
    print(f"{len(alvo)} itens, {tot / 1e6:.0f} MB {'(finais incluidos)' if a.incluir_finais else '(cortes finais PRESERVADOS)'}")
    if not a.confirmar:
        print("simulacao: nada foi apagado. Use --confirmar depois de o usuario aprovar a limpeza.")
        return
    antes = shutil.disk_usage(p).free
    for f in alvo:
        if f.is_file():
            f.unlink(missing_ok=True)
        elif f.is_dir():
            shutil.rmtree(f, ignore_errors=True)
    for d in ("naked", "previa", "previas", "revisao_tela"):
        shutil.rmtree(p / d, ignore_errors=True) if (p / d).exists() and not any((p / d).iterdir()) else None
    print(f"espaco livre recuperado no volume: {(shutil.disk_usage(p).free - antes) / 1e6:.0f} MB")


# ---------------------------------------------------------------- respiros e montagem por frase de abertura
def _energia(wav):
    import wave, numpy as np
    w = wave.open(str(wav)); x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(float); sr = w.getframerate(); w.close()
    h = int(sr * 0.01); n = len(x) // h
    e = np.sqrt((x[:n * h].reshape(n, h) ** 2).mean(1)); e = np.convolve(e, np.ones(3) / 3, "same")
    return e, max(float(np.percentile(e, 99)) * 0.04, 50.0)


def cmd_respiros(a):
    """Acha os respiros (silencios >= 0.20 s) no audio do episodio inteiro. Palavra do Whisper nao tem pausa (fim = inicio da proxima)."""
    p = proj(a)
    wav = p / "audio.wav"
    if not wav.exists():
        sh(["ffmpeg", "-v", "error", "-y", "-i", a.video, "-ac", "1", "-ar", "16000", str(wav)])
    e, thr = _energia(wav)
    sil, k = [], 0
    while k < len(e):
        if e[k] < thr:
            j = k
            while j < len(e) and e[j] < thr:
                j += 1
            if (j - k) >= 20:
                sil.append([round(k / 100, 2), round(j / 100, 2)])
            k = j
        else:
            k += 1
    jsave(p / "respiros.json", sil)
    import numpy as np; np.save(p / "energia.npy", e.astype("float32"))
    wav.unlink(missing_ok=True)
    print(f"{len(sil)} respiros (>=0.20 s) em {len(e) / 100 / 60:.1f} min; limiar de energia {thr:.0f}")


def _norm(x):
    import unicodedata
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFD", x.lower()).encode("ascii", "ignore").decode())


def _achar(w, frase, hint):
    alvo = [_norm(t) for t in frase.split()]
    nw = [_norm(x["w"]) for x in w]
    hits = [i for i in range(len(w) - len(alvo) + 1) if nw[i:i + len(alvo)] == alvo]
    if not hits:
        sys.exit(f"frase nao encontrada: '{frase}'")
    return min(hits, key=lambda i: abs(w[i]["s"] - hint)), len(alvo)


def _pausas(p):
    """Pausas REAIS do episodio: energia < 10% da voz (p90) por >= 150 ms."""
    import numpy as np
    en = np.load(p / "energia.npy"); m = en < 0.10 * np.percentile(en, 90)
    out, k = [], 0
    while k < len(m):
        if m[k]:
            j = k
            while j < len(m) and m[j]: j += 1
            if j - k >= 15: out.append((k / 100, j / 100))
            k = j
        else: k += 1
    return out


def _limites(p, w, sil, i, j):
    """Entrada e saida DENTRO de uma pausa real (>= 150 ms). Os tempos brutos do Whisper atrasam 0,2 a 0,4 s: a pausa
    do FIM e a que comeca perto de (fim bruto - 0,35 s); a do INICIO e a ultima que termina ate o inicio bruto + 0,10 s.
    Devolve (ini, fim, ok); a conferencia por transcricao do trecho e feita depois (_conferir_trecho)."""
    P = _pausas(p); s0, e0 = w[i]["s"], w[j]["e"]
    pre = [(a, b) for a, b in P if s0 - 0.7 <= b <= s0 + 0.10]
    pos = [(a, b) for a, b in P if e0 - 0.9 <= a <= e0 + 0.7 and a >= w[j]["s"] + 0.3 * (e0 - w[j]["s"])]   # a pausa tem de vir DEPOIS do corpo da ultima palavra (T37: cortava "cerebro" na micropausa antes dela)
    ini, ok1 = ((lambda a, b: b - min(0.12, (b - a) / 2))(*max(pre, key=lambda x: x[1])), True) if pre else (s0 - 0.10, False)
    fim, ok2 = ((lambda a, b: a + min(0.20, (b - a) / 2))(*min(pos, key=lambda x: abs(x[0] - (e0 - 0.35)))), True) if pos else (e0 + 0.05, False)
    return round(ini, 2), round(fim, 2), ok1 and ok2


def _conferir_trecho(fonte, off, d, esperado):
    """Transcreve o trecho montado e compara as 2 primeiras e as 2 ultimas palavras com o texto esperado (acha palavra cortada ou sobrando)."""
    wav = Path(fonte).with_name("_conf.wav")
    sh(["ffmpeg", "-v", "error", "-y", "-ss", str(off), "-t", str(d), "-i", str(fonte), "-vn", "-ac", "1", "-ar", "16000", str(wav)])
    r = subprocess.run(["whisper-cli", "-m", str(WHISPER_MODEL), "-l", "pt", "-f", str(wav), "-nt", "-np"], capture_output=True, text=True).stdout
    wav.unlink(missing_ok=True)
    got = [_norm(x) for x in r.split() if _norm(x)]; exp = [_norm(x) for x in esperado.split() if _norm(x)]
    if len(got) < 2 or len(exp) < 2: return False, r.strip()
    return (got[:2] == exp[:2] or got[0] == exp[0]) and (got[-2:] == exp[-2:] or got[-1] == exp[-1]), r.strip()


def _cands(p, w, sil, i, j):
    """Candidatos de entrada e saida (todas as pausas reais plausiveis), do mais provavel ao menos."""
    P = _pausas(p); s0, e0 = w[i]["s"], w[j]["e"]
    pre = sorted([b - min(0.12, (b - a) / 2) for a, b in P if s0 - 2.6 <= b <= s0 + 0.10], key=lambda x: abs(x - s0))[:8]
    pos = sorted([a + min(0.20, (b - a) / 2) for a, b in P if e0 - 0.9 <= a <= e0 + 0.9 and a >= w[j]["s"] + 0.3 * (e0 - w[j]["s"])], key=lambda x: abs(x - (e0 - 0.35)))[:4]
    ef = p / "energia.npy"
    if ef.exists():   # minimos de energia (sem exigir 150 ms de silencio): a juncao entre "so," e "voce" costuma ser so um vale
        import numpy as np
        en = np.convolve(np.load(ef), np.ones(5) / 5, "same")
        def vales(t0, t1):
            a0, b0 = max(0, int(t0 * 100)), int(t1 * 100); seg = en[a0:b0]
            return [(a0 + k) / 100 for k in range(2, len(seg) - 2) if seg[k] == seg[k - 2:k + 3].min() and seg[k] < 0.25 * float(np.percentile(en, 90))]
        pre += sorted(vales(s0 - 2.6, s0 + 0.7), key=lambda x: abs(x - s0))[:10]
        pos += sorted([v for v in vales(e0 - 0.7, e0 + 0.7) if v >= w[j]["s"] + 0.3 * (e0 - w[j]["s"])], key=lambda x: abs(x - (e0 - 0.35)))[:5]
    return [round(x, 2) for x in pre] or [round(s0 - 0.10, 2)], [round(x, 2) for x in pos] or [round(e0 + 0.05, 2)]


def _nota_trecho(video, s, e, esperado):
    """Transcreve o audio da FONTE entre s e e; devolve quantas das 2 primeiras e 2 ultimas palavras batem (0 a 4) e o texto."""
    wav = Path(video).with_name("_cand.wav")
    sh(["ffmpeg", "-v", "error", "-y", "-ss", str(s), "-t", str(e - s), "-i", str(video), "-vn", "-ac", "1", "-ar", "16000", str(wav)])
    r = subprocess.run(["whisper-cli", "-m", str(WHISPER_MODEL), "-l", "pt", "-f", str(wav), "-nt", "-np"], capture_output=True, text=True).stdout
    wav.unlink(missing_ok=True)
    got = [_norm(x) for x in r.split() if _norm(x)]; exp = [_norm(x) for x in esperado.split() if _norm(x)]
    if len(got) < 2 or len(exp) < 2: return 0, 0, r.strip()
    return sum(a == b for a, b in zip(got[:2], exp[:2])), sum(a == b for a, b in zip(got[-2:], exp[-2:])), r.strip()


def _refinar(video, p, w, sil, i, j, s_, e_):
    """Testa as pausas candidatas e fica com a que a transcricao confirma (primeiras 2 e ultimas 2 palavras)."""
    esp = " ".join(x["w"] for x in w[i:j + 1]); ci, cf = _cands(p, w, sil, i, j)
    bi, bs = s_, -1
    for x in ([s_] + [c for c in ci if c != s_]):
        a_, _, _ = _nota_trecho(video, x, max(x + 1.0, e_), esp)
        if a_ > bs: bi, bs = x, a_
        if a_ == 2: break
    bf, bt = e_, -1
    for x in ([e_] + [c for c in cf if c != e_]):
        _, b_, _ = _nota_trecho(video, bi, x, esp)
        if b_ > bt: bf, bt = x, b_
        if b_ == 2: break
    return bi, bf, bs == 2 and bt == 2


def _apos(w, frase, i0, lim):
    alvo = [_norm(t) for t in frase.split()]
    nw = [_norm(x["w"]) for x in w]
    for i in range(i0, min(lim, len(w) - len(alvo) + 1)):
        if nw[i:i + len(alvo)] == alvo:
            return i, len(alvo)
    sys.exit(f"frase nao encontrada: '{frase}' (a partir do indice {i0})")


def cmd_montagem(a):
    """Monta cada corte por TRECHOS (abertura-gancho no inicio, tangentes removidas) a partir do video original.
    spec: {"ID": {"busca": [t_ini, t_fim], "trechos": [["frase inicial", "frase final"], ...], "ajustes": {"palavra": "Palavra"}}}
    Gera corte_NN/fonte.mp4 (1920x1080, cortes secos com 15 ms de fade no audio), corte_NN/words_mont.json e montagem.json."""
    p = proj(a)
    w = jload(p / "words_all.json"); sil = jload(p / "respiros.json"); spec = jload(Path(a.spec)); sel = {c["id"]: c for c in jload(p / "selecionados.json")}
    gl = load_glossary(a.glossario)
    mont = jload(p / "montagem.json") if (p / "montagem.json").exists() else {}
    for sid, sp in spec.items():
        c = sel[int(sid)]; out = p / f"corte_{c['id']:02d}"; out.mkdir(exist_ok=True)
        lo, hi = sp["busca"]
        i0 = next(k for k, x in enumerate(w) if x["s"] >= lo); i1 = next(k for k, x in enumerate(w) if x["s"] > hi)
        segs = []
        for tr in sp["trechos"]:
            ini, fim = tr[0], tr[1]; opc = tr[2] if len(tr) > 2 else {}
            i, _ = _apos(w, ini, i0, i1); j0, n = _apos(w, fim, i, i1); j = j0 + n - 1
            s_, e_, resp = _limites(p, w, sil, i, j)
            s_, e_, ok_ref = _refinar(a.video, p, w, sil, i, j, s_, e_); pass   # o respiro vem da pausa real; a transcricao so escolhe entre candidatas
            deriva = 0.0   # tempo bruto do Whisper pode estar ate ~2 s fora do audio real (T40): mede o ataque real da voz e corrige o trecho inteiro
            ef_ = p / "energia.npy"
            if ef_.exists():
                import numpy as np
                en_ = np.load(ef_); lim_ = 0.10 * float(np.percentile(en_, 90))
                on_ = next((k / 100 for k in range(int(s_ * 100), min(len(en_) - 5, int((s_ + 2.0) * 100))) if (en_[k:k + 5] > lim_).all()), None)
                if on_ is not None and abs(on_ - w[i]["s"]) > 0.5: deriva = round(on_ - w[i]["s"], 2)
            segs.append({"i": i, "j": j, "s": s_, "e": e_, "deriva": deriva, "respiro": resp, "pausa_real": resp, "fim": fim, "pont": opc.get("pont", ".")})
        for g in segs:   # um trecho nunca invade o inicio de outro trecho da mesma fonte (sobra o comeco da palavra seguinte)
            for h in segs:
                if h is not g and g["s"] < h["s"] < g["e"]:
                    g["e"] = round(h["s"] - 0.02, 2)
        off = 0.0
        for g in segs:
            g["off"] = round(off, 3); off += g["e"] - g["s"]
        dur = round(off, 2)
        fc, cat = [], ""
        for k, g in enumerate(segs):
            d = g["e"] - g["s"]
            fc.append(f"[0:v]trim=start={g['s']}:end={g['e']},setpts=PTS-STARTPTS[v{k}]")
            fc.append(f"[0:a]atrim=start={g['s']}:end={g['e']},asetpts=PTS-STARTPTS,afade=t=in:d=0.015,afade=t=out:st={d - 0.015:.3f}:d=0.015[a{k}]")
            cat += f"[v{k}][a{k}]"
        fc.append(f"{cat}concat=n={len(segs)}:v=1:a=1[v][a]")
        fonte = out / "fonte.mp4"
        sh(["ffmpeg", "-v", "error", "-y", "-i", a.video, "-filter_complex", ";".join(fc), "-map", "[v]", "-map", "[a]",
            "-c:v", "libx264", "-crf", "10", "-preset", "fast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "256k", str(fonte)])
        # palavras: texto corrigido da revisao quando o trecho esta dentro do corte original; senao, bruto + glossario + ajustes
        orig = []
        if str(c["id"]) in (jload(p / "aprovados.json") if (p / "aprovados.json").exists() else {}):
            t0 = w[c["i"]]["s"]
            orig = [dict(x, s=round(x["s"] + t0, 2), e=round(x["e"] + t0, 2)) for x in words_from_review(p, c)]
        words = []
        for g in segs:
            seg = []
            dentro = [x for x in orig if g["s"] - 0.02 <= (x["s"] + x["e"]) / 2 <= g["e"] + 0.02]
            if dentro and abs(dentro[0]["s"] - w[g["i"]]["s"]) < 0.6 and abs(dentro[-1]["e"] - w[g["j"]]["e"]) < 0.9:
                src = [{"w": x["w"], "s": x["s"], "e": x["e"]} for x in dentro]
            else:
                src = []
                for x in w[g["i"]:g["j"] + 1]:
                    key = re.sub(r"[^\wÀ-ú-]", "", x["w"]).lower()
                    t = x["w"]
                    if key in gl: t = gl[key] + re.sub(r"^[\wÀ-ú-]+", "", x["w"])
                    src.append({"w": t, "s": x["s"], "e": x["e"]})
            ult = _norm(g["fim"].split()[-1]); ult_raw = re.sub(r"[^\wÀ-ú-]", "", g["fim"].split()[-1]).lower()
            alvos = {ult, _norm(gl.get(ult_raw, ult_raw))}
            ks = [k for k, x in enumerate(src) if _norm(x["w"]) in alvos]
            if ks: src = src[:ks[-1] + 1]            # nada alem da ultima palavra do trecho (o tempo interpolado da revisao pode vazar)
            if src:
                src[0]["w"] = src[0]["w"][0].upper() + src[0]["w"][1:]
                u = src[-1]["w"].rstrip(",;:")
                src[-1]["w"] = u if u[-1] in ".?!" else u + g["pont"]
            for x in src:
                key = re.sub(r"[^\wÀ-ú-]", "", x["w"]).lower()
                if key in sp.get("ajustes", {}): x["w"] = sp["ajustes"][key] + re.sub(r"^[\wÀ-ú-]+", "", x["w"])
                seg.append({"w": x["w"], "s": round(max(g["off"], x["s"] + g.get("deriva", 0) - g["s"] + g["off"]), 2), "e": round(min(g["off"] + g["e"] - g["s"], x["e"] + g.get("deriva", 0) - g["s"] + g["off"]), 2)})
            words += seg
        for l in lines_of(words):
            words[l[-1]]["br"] = True
        for n_, l in enumerate(lines_of(words)):
            cand = [words[i] for i in l if len(re.sub(r"\W", "", words[i]["w"])) >= 6]
            if cand and n_ % 2 == 0:
                max(cand, key=lambda x: len(x["w"]))["k"] = True
        jsave(out / "words_mont.json", words)
        mont[str(c["id"])] = {"dur": dur, "fonte": str(fonte), "trechos": segs}
        for g in segs:
            esp_ = " ".join(x["w"] for x in w[g["i"]:g["j"] + 1]); ok_, tx_ = _conferir_trecho(fonte, g["off"], g["e"] - g["s"], esp_)
            g["conferido"] = ok_
            print(f"   trecho {g['off']:.1f}s: pausa nas duas pontas={g['pausa_real']} | transcricao {'CONFERE' if ok_ else 'DIVERGE'}: ...{tx_[:40]}|{tx_[-40:]}")
        print(f"#{c['id']} montado: {len(segs)} trechos, {dur}s, respiro no fim={'sim' if segs[-1]['respiro'] else 'NAO'}")
        for g in segs:
            print(f"   {g['off']:5.1f}s <- fonte {g['s']:.1f}-{g['e']:.1f}: {' '.join(x['w'] for x in w[g['i']:g['j'] + 1])[:150]}")
    jsave(p / "montagem.json", mont)


def cmd_montar(a):
    """Monta os cortes pela FRASE DE ABERTURA e pela FRASE FINAL (spec json), com inicio no ataque da voz e fim no respiro."""
    p = proj(a)
    w = jload(p / "words_all.json"); sil = jload(p / "respiros.json"); spec = jload(Path(a.spec))
    teto = R["cortes"]["duracao_max_s"]; out = []
    for sp in spec:
        i, _ = _achar(w, sp["ini"], sp["hint"])
        j0, n = _achar(w, sp["fim"], sp["hint"] + 20)
        j = j0 + n - 1
        s0 = w[i]["s"]
        on = [b for (_, b) in sil if s0 - 0.30 <= b <= s0 + 0.15]
        ini = (min(on, key=lambda b: abs(b - s0)) if on else s0) - 0.10
        e0 = w[j]["e"]
        nxt = [(x, y) for (x, y) in sil if e0 - 0.15 <= x <= e0 + 0.90]
        if nxt:
            x, y = nxt[0]; fim = x + min(0.25, (y - x) / 2); resp = True
        else:
            fim = e0 + 0.05; resp = False
            ef = p / "energia.npy"
            if ef.exists():   # sem silencio de 0,20 s: ponto de menor energia (60 ms) logo apos o fim da frase
                import numpy as np
                en = np.load(ef); thr_ = max(float(np.percentile(en, 99)) * 0.04, 50.0)
                a0, b0 = int((e0 - 0.05) * 100), int((e0 + 0.70) * 100)
                m = np.convolve(en[a0:b0], np.ones(6) / 6, "valid"); k0 = int(np.argmin(m))
                if m[k0] < 0.35 * thr_:
                    fim = (a0 + k0) / 100 + 0.03; resp = True
        dur = fim - ini
        c = {"id": sp["id"], "i": i, "j": j, "s": round(ini, 2), "e": round(fim, 2), "dur": round(dur, 1), "respiro": resp,
             "nota": sp["nota"], "rank": sp["nota"], "motivo": sp["motivo"], "gancho": sp.get("gancho", ""),
             "text": " ".join(x["w"] for x in w[i:j + 1])}
        out.append(c)
        av = ("" if resp else "  AVISO: sem respiro perto do fim") + (f"  ACIMA DO TETO DE {teto}s" if dur > teto + 0.05 else "")
        print(f"#{c['id']:>2} nota {c['nota']} {c['s']:.1f}-{c['e']:.1f}s dur {c['dur']}s respiro={'sim' if resp else 'NAO'}{av}")
        print(f"     abre : {' '.join(x['w'] for x in w[i:i + 12])}")
        print(f"     fecha: {' '.join(x['w'] for x in w[max(i, j - 9):j + 1])}")
    jsave(p / "selecionados.json", sorted(out, key=lambda c: c["s"]))


def cmd_verify(a):
    pr = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height,r_frame_rate,duration", "-of", "json", a.arquivo]))["streams"]
    v = next(s for s in pr if s["codec_type"] == "video")
    nativo = R["resolucao"].get("modo") == "nativo"
    ok_res = int(v["height"]) >= 1080 if nativo else (int(v["width"]) >= 1080 and int(v["height"]) >= 1920)
    print(f"resolucao {v['width']}x{v['height']} {'OK' if ok_res else 'ABAIXO DO MINIMO - REPROVADO'}; duracao {float(v['duration']):.1f}s; fps {v['r_frame_rate']}")
    if getattr(a, "fonte_fator", None) and a.fonte_fator > 1.001:
        print(f"AVISO: recorte ampliado {a.fonte_fator:.2f}x; nao e resolucao nativa (fonte 1080p -> faixa vertical de 607 px).")
    lu = subprocess.run(["ffmpeg", "-hide_banner", "-i", a.arquivo, "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", lu)
    print(f"loudness {m[-1] if m else '?'} LUFS (alvo {R['audio']['loudness_alvo_lufs']})")
    if a.palavras:
        clip_v = getattr(a, "clip_v", None) or getattr(a, "base", None) or a.arquivo
        box, rows, bad = check_safe(clip_v, a.palavras, estilo=getattr(a, 'legenda', None), hl=getattr(a, 'hl', None), tam=getattr(a, 'tam', None))
        print(f"safe zone universal (ESTIMADA) x{box[0]}-{box[2]} y{box[1]}-{box[3]}")
        for t, bb, ok in rows:
            print(f"  t={t:.1f}s legenda ocupa x{bb[0]}-{bb[2]} y{bb[1]}-{bb[3]} {'dentro' if ok else 'FORA'}")
        print("safe zone:", "APROVADA nas amostras" if not bad and rows else f"REPROVADA em {bad} amostras" if rows else "nao medida")


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="c", required=True)
    for n, f in [("transcribe", cmd_transcribe), ("candidates", cmd_candidates), ("select", cmd_select), ("review", cmd_review), ("apply", cmd_apply), ("render", cmd_render), ("briefing", cmd_briefing), ("naked", cmd_naked), ("preflight", cmd_preflight), ("revisao-html", cmd_revisao_html), ("limpar", cmd_limpar), ("respiros", cmd_respiros), ("montar", cmd_montar), ("montagem", cmd_montagem), ("verify", cmd_verify)]:
        s = sp.add_parser(n); s.set_defaults(f=f)
        if n in ("transcribe", "render", "naked"): s.add_argument("video")
        if n == "verify": s.add_argument("arquivo"); s.add_argument("--palavras"); s.add_argument("--base", help="video vertical SEM legenda (v.mp4) para medir a legenda")
        if n != "verify": s.add_argument("--proj", required=True)
        if n == "briefing":
            s.add_argument("--paleta"); s.add_argument("--cor"); s.add_argument("--legenda", required=True); s.add_argument("--edicao", required=True, choices=["limpa", "destaques", "ambas", "naked", "todas"])
            s.add_argument("--fonte"); s.add_argument("--cliente", default=""); s.add_argument("--forcar", action="store_true")
        if n in ("transcribe", "review"): s.add_argument("--glossario")
        if n == "transcribe": s.add_argument("--limit", type=int)
        if n == "select": s.add_argument("--n", type=int)
        if n == "apply": s.add_argument("--edits", required=True); s.add_argument("--approve", action="store_true"); s.add_argument("--ids", type=int, nargs="*")
        if n == "naked": s.add_argument("--id", type=int, default=0)
        if n == "revisao-html": s.add_argument("video"); s.add_argument("--ids", type=int, nargs="+", required=True); s.add_argument("--sugestoes")
        if n == "limpar": s.add_argument("--confirmar", action="store_true"); s.add_argument("--incluir-finais", action="store_true")
        if n == "respiros": s.add_argument("video")
        if n == "montar": s.add_argument("--spec", required=True)
        if n == "montagem": s.add_argument("video"); s.add_argument("--spec", required=True); s.add_argument("--glossario")
        if n == "preflight": s.add_argument("--skills", required=True); s.add_argument("--leu", required=True)
        if n == "render": s.add_argument("--fonte-legenda", dest="fonte_legenda"); s.add_argument("--id", type=int, required=True); s.add_argument("--edicao", choices=["limpa", "destaques"]); s.add_argument("--legenda"); s.add_argument("--forcar", action="store_true"); s.add_argument("--cor", help="hex do destaque da legenda"); s.add_argument("--paleta", help="id de preset da paleta CineLabs (le a cor de acento)")
    a = ap.parse_args()
    if a.c not in ("preflight", "verify"):
        exige_preflight(a)
    a.f(a)


if __name__ == "__main__":
    main()
