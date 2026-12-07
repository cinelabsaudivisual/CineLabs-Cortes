#!/usr/bin/env python3
"""Servidor local da interface CineLabs-Cortes (stdlib, http://127.0.0.1:8766). Independente da CineLabs/vtool.
Pagina inicial -> upload ou link -> edicao, paleta, legenda -> transcricao, candidatos, notas (claude -p), selecao -> revisao das linhas -> render com progresso."""
import shutil, json, os, re, subprocess, sys, threading, time, unicodedata, urllib.parse, shutil
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent)); import caminhos; PY = caminhos.PY; CLI = str(HERE / "scripts/cortes.py")
UP = HERE / "uploads"; UP.mkdir(exist_ok=True); TRAB = HERE / "trabalho"; TRAB.mkdir(exist_ok=True)
IDX = HERE / "projetos_index.json"; LOCK = threading.Lock()
ENV = dict(os.environ, KMP_DUPLICATE_LIB_OK="TRUE", **caminhos.chrome_env())
R = json.load(open(HERE / "regras.json"))
EDICOES = {"naked": ("NAKED", "Só o corte reenquadrado em 9:16, sem legenda nem destaque. Áudio original."),
           "limpa": ("LIMPA", "Corte 9:16 com legenda animada palavra a palavra, revisada. Sem recorte da pessoa."),
           "destaques": ("COM DESTAQUES", "Tudo da limpa + palavra de destaque atrás do narrador e zoom de ênfase.")}
LEGENDAS = {"editorial-highlight": "Revista, palavra-chave em tarja", "retro-typer": "Máquina de escrever com cursor",
            "rolodex-flip": "Palavra a palavra virando como rolodex", "smoke-exit": "Palavras pesadas que dissolvem em fumaça"}

def slug(x): return re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFD", x.lower()).encode("ascii", "ignore").decode()).strip("-") or "projeto"
def jl(f, d=None):
    try: return json.load(open(f))
    except Exception: return d
def js(f, o): json.dump(o, open(f, "w"), ensure_ascii=False, indent=1)
def indice(): return jl(IDX, {})
def pasta(pid):
    i = indice(); return Path(i[pid]) if pid in i else None
def estado(pid): return jl(pasta(pid) / "estado.json") if pasta(pid) else None
def grava(pid, **kw):
    with LOCK:
        f = pasta(pid) / "estado.json"; e = jl(f, {}); e.update(kw); js(f, e); return e
def etapa(pid, eid, st=None, pct=None, msg=None):
    with LOCK:
        f = pasta(pid) / "estado.json"; e = jl(f, {})
        for x in e["etapas"]:
            if x["id"] == eid:
                if st: x["estado"] = st
                if pct is not None: x["pct"] = pct
                if msg is not None: x["msg"] = msg
        e["etapa_atual"] = eid; js(f, e)
def log(pid, linha):
    with open(pasta(pid) / "log.txt", "a") as f: f.write(linha.rstrip() + "\n")
def rodar(pid, cmd, cwd=None):
    """Roda um comando, grava a saida no log e falha com a ultima linha de erro."""
    log(pid, "$ " + " ".join(str(c) for c in cmd)[:300])
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, env=ENV, cwd=cwd)
    out = (r.stdout + r.stderr)
    for l in out.splitlines():
        if l.strip() and not l.startswith(("INFO", "W0", "I0")): log(pid, l[:300])
    if r.returncode: raise RuntimeError((out.strip().splitlines() or ["erro"])[-1][:300])
    return r.stdout

ETAPAS = [("baixar", "Obter o vídeo"), ("preflight", "Diretrizes e skills"), ("transcrever", "Transcrever (Whisper local)"), ("candidatos", "Achar candidatos a corte"),
          ("notas", "Nota viral de cada candidato (gancho nos 3 s)"), ("selecionar", "Selecionar os melhores cortes"), ("revisao", "Preparar a revisão das legendas"),
          ("aguardando", "Sua revisão das legendas"), ("render", "Renderizar as edições")]

def criar(d):
    if d.get("paleta") == "padrao": d = dict(d, paleta=None, cor="#c2412d")
    cliente = d.get("cliente") or "Sem cliente"; nome = d.get("nome") or "Projeto"
    pid = slug(cliente) + "_" + slug(nome); pid += "" if pid not in indice() else "_" + time.strftime("%H%M%S")
    base = TRAB / pid   # pasta de trabalho temporaria; some quando os cortes sao salvos
    base.mkdir(parents=True, exist_ok=True)
    with LOCK: i = indice(); i[pid] = str(base); js(IDX, i)
    e = {"id": pid, "nome": nome, "cliente": cliente, "criado": time.strftime("%Y-%m-%d %H:%M:%S"), "link": d.get("link"), "arquivo": d.get("arquivo"),
         "edicoes": d.get("edicoes") or ["destaques"], "paleta": d.get("paleta"), "cor": d.get("cor"), "legenda": d.get("legenda") or "editorial-highlight",
         "fonte": d.get("fonte") or "Anton", "fonte_legenda": d.get("fonte_legenda"), "minimo": int(d.get("minimo") or R["cortes"]["minimo_por_video"]), "glossario": d.get("glossario") or "",
         "etapas": [{"id": a, "nome": b, "estado": "pendente", "pct": 0, "msg": ""} for a, b in ETAPAS], "etapa_atual": "baixar", "erro": None, "cortes": []}
    js(base / "estado.json", e); threading.Thread(target=pipeline, args=(pid,), daemon=True).start(); return pid

def clipe_vertical(pid, v, c, out):
    """Previa da revisao em 9:16 (reenquadro com rastreio de rosto, o mesmo do render), 360x640 com audio."""
    d = out / "_tmp"; d.mkdir(exist_ok=True); n = f"{c['id']:02d}"
    rodar(pid, [PY, str(HERE / "scripts/reframe.py"), v, str(c["s"]), str(c["dur"] + 0.2), d / f"v{n}.mp4", "--modo", "vertical"])
    rodar(pid, ["ffmpeg", "-v", "error", "-y", "-i", d / f"v{n}.mp4", "-ss", str(c["s"]), "-t", str(c["dur"] + 0.2), "-i", v, "-map", "0:v", "-map", "1:a", "-vf", "scale=360:640:flags=lanczos", "-c:v", "libx264", "-crf", "26", "-preset", "veryfast", "-c:a", "aac", "-b:a", "96k", "-shortest", "-movflags", "+faststart", out / f"corte_{n}.mp4"])
    (d / f"v{n}.mp4").unlink(missing_ok=True)

def pipeline(pid):
    p = pasta(pid); e = estado(pid)
    try:
        etapa(pid, "baixar", "rodando", 5, "")
        v = p / "video.mp4"
        if e.get("link"):
            rodar(pid, ["yt-dlp", "-f", "bv*[height<=1080]+ba/b[height<=1080]/b", "--merge-output-format", "mp4", "-o", str(v), e["link"]])
        elif e.get("arquivo") and not v.exists():
            v.symlink_to(Path(e["arquivo"]).resolve())   # leitura no lugar: o bruto fica intocado e nao e duplicado
        if not v.exists(): raise RuntimeError("vídeo não encontrado")
        pr = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "json", str(v)]))["streams"][0]
        if min(pr["width"], pr["height"]) < 1080: raise RuntimeError(f"vídeo {pr['width']}x{pr['height']} abaixo de 1080p (regra do projeto)")
        etapa(pid, "baixar", "ok", 100, f"{pr['width']}x{pr['height']}")
        etapa(pid, "preflight", "rodando", 30)
        sk = ",".join(R["preflight"]["skills_obrigatorias"]); lei = ",".join(R["preflight"]["leituras_obrigatorias"])
        rodar(pid, [PY, CLI, "preflight", "--proj", p, "--skills", sk, "--leu", lei])
        etapa(pid, "preflight", "ok", 100, "rubrica das skills embutida nas notas; regras e lições lidas pela ferramenta")
        gl = e.get("glossario") or (str(HERE / "glossarios" / (slug(e["cliente"]) + ".txt")) if (HERE / "glossarios" / (slug(e["cliente"]) + ".txt")).exists() else None)
        etapa(pid, "transcrever", "rodando", 10, "pode levar alguns minutos")
        rodar(pid, [PY, CLI, "transcribe", v, "--proj", p] + (["--glossario", gl] if gl else []))
        etapa(pid, "transcrever", "ok", 100)
        etapa(pid, "candidatos", "rodando", 30)
        rodar(pid, [PY, CLI, "candidates", "--proj", p]); etapa(pid, "candidatos", "ok", 100)
        etapa(pid, "notas", "rodando", 10, "claude -p com a rubrica de virality e hook-writer")
        pontuar(pid, p); etapa(pid, "notas", "ok", 100)
        etapa(pid, "selecionar", "rodando", 30, "")
        env_min = dict(ENV, CORTES_MIN=str(e["minimo"]))
        r = subprocess.run([PY, CLI, "select", "--proj", str(p)], capture_output=True, text=True, env=env_min)
        log(pid, r.stdout[-1500:] + r.stderr[-300:])
        if r.returncode: raise RuntimeError((r.stdout + r.stderr).strip().splitlines()[-1][:300])
        etapa(pid, "selecionar", "ok", 100)
        etapa(pid, "revisao", "rodando", 20)
        rodar(pid, [PY, CLI, "review", "--proj", p] + (["--glossario", gl] if gl else []))
        etapa(pid, "revisao", "rodando", 30, "revisão gramatical automática (sugestões, nada é trocado sozinho)")
        try: rodar(pid, [PY, str(HERE / "scripts/gramatica.py"), p] + (["--glossario", gl] if gl else []) + ["--cliente", e["cliente"]])
        except Exception as ex: log(pid, "revisão gramatical indisponível: " + str(ex)[:200])
        sel = jl(p / "selecionados.json"); out = p / "revisao_tela"; out.mkdir(exist_ok=True)
        for k, c in enumerate(sel):
            clipe_vertical(pid, v, c, out)
            etapa(pid, "revisao", "rodando", 20 + int(80 * (k + 1) / len(sel)), f"clipe {k + 1}/{len(sel)}")
        etapa(pid, "revisao", "ok", 100); etapa(pid, "aguardando", "rodando", 0, "abra a aba Revisão e aprove os cortes")
        grava(pid, cortes=[{"id": c["id"], "s": c["s"], "dur": c["dur"], "nota": c.get("rank"), "motivo": c.get("motivo", "")} for c in sel])
    except Exception as ex:
        log(pid, "ERRO: " + str(ex)); grava(pid, erro=str(ex))
        e = estado(pid)
        for x in e["etapas"]:
            if x["estado"] == "rodando": etapa(pid, x["id"], "erro", None, str(ex)[:200])

def pontuar(pid, p):
    cand = (p / "candidates.md").read_text()
    rub = (HERE / "references/rubrica.md").read_text()
    pr = ("Voce e analista de viralidade de cortes verticais (Reels/Shorts) e aplica as skills virality e hook-writer. Dê nota de 0 a 100 a CADA candidato abaixo, pela rubrica. "
          "O gancho dos 3 primeiros segundos pesa mais; a ideia deve abrir e fechar dentro do corte; tema de saude: sem promessa terapeutica nem alarmismo (perde nota). "
          "Quando houver 'FINS POSSIVEIS', escolha a duracao que fecha a ideia em respiro e informe dur_alvo (numero de segundos de uma das opcoes).\n\nRUBRICA:\n" + rub[:6000] +
          "\n\nCANDIDATOS:\n" + cand[:60000] + '\n\nResponda SOMENTE com JSON {"<id>":{"nota":0,"motivo":"2 frases: o que pesa a favor e o que pesa contra","criterios":{"gancho":0,"fala_ao_espectador":0,"curiosidade":0,"ideia_completa":0,"seguranca_saude":0,"funciona_no_mudo":0},"risco":"vazio ou um aviso curto","dur_alvo":0}} para todos os ids. Cada criterio de 0 a 10, coerente com a nota (que vai de 0 a 100).')
    r = subprocess.run(["claude", "-p", "--model", "claude-sonnet-5-5", "--tools", "", "--no-session-persistence", "--output-format", "json"], input=pr, capture_output=True, text=True, timeout=600)
    d = json.loads(r.stdout) if r.stdout.strip().startswith("{") else {}
    if r.returncode or d.get("is_error"): raise RuntimeError("claude -p indisponível (rode `claude auth login`): " + str(d.get("result") or r.stderr)[:150])
    m = re.search(r"\{.*\}", d["result"], re.S)
    if not m: raise RuntimeError("notas sem JSON")
    sc = json.loads(m.group(0))
    for k, v in sc.items():
        if not v.get("dur_alvo"): v.pop("dur_alvo", None)
    js(p / "scores.json", sc); log(pid, f"notas: {len(sc)} candidatos")

def render_job(pid, ids):
    p = pasta(pid); e = estado(pid); v = p / "video.mp4"
    try:
        etapa(pid, "aguardando", "ok", 100); etapa(pid, "render", "rodando", 0)
        cmd = [PY, CLI, "briefing", "--proj", p, "--legenda", e["legenda"], "--edicao", ("todas" if len(e["edicoes"]) == 3 else "ambas" if set(e["edicoes"]) == {"limpa", "destaques"} else e["edicoes"][0]), "--fonte", e["fonte"], "--cliente", e["cliente"]]
        cmd += ["--paleta", e["paleta"]] if e.get("paleta") else ["--cor", e["cor"]]
        rodar(pid, cmd)
        tarefas = [(i, ed) for i in ids for ed in e["edicoes"]]; feitos = []
        for k, (i, ed) in enumerate(tarefas):
            etapa(pid, "render", "rodando", int(100 * k / len(tarefas)), f"corte #{i}, edição {ed}")
            try:
                if ed == "naked": rodar(pid, [PY, CLI, "naked", v, "--proj", p, "--id", i])
                else:
                    d = p / f"corte_{i:02d}"; d.mkdir(exist_ok=True)
                    if ed == "destaques":
                        rodar(pid, [PY, "-c", "import sys,json;sys.path.insert(0,sys.argv[1]);import cortes;from pathlib import Path;p=Path(sys.argv[2]);c=next(x for x in json.load(open(p/'selecionados.json')) if x['id']==int(sys.argv[3]));json.dump(cortes.words_from_review(p,c),open(p/f'corte_{int(sys.argv[3]):02d}'/'words_analise.json','w'),ensure_ascii=False)", HERE / "scripts", p, i])
                        rodar(pid, [PY, str(HERE / "scripts/analisar.py"), d / "words_analise.json", d, "--assunto", e["nome"]])
                    cmd = [PY, CLI, "render", v, "--proj", p, "--id", i, "--edicao", ed, "--legenda", e["legenda"]] + (["--fonte-legenda", e["fonte_legenda"]] if (ed == "limpa" and e.get("fonte_legenda")) else []) + (["--paleta", e["paleta"]] if e.get("paleta") else ["--cor", e["cor"]])
                    txt = rodar(pid, cmd); (d / "render.log").write_text(txt)
                    if "BLOQUEADO" in txt or "REPROVADO" in txt: raise RuntimeError("reprovado nas medições: veja o log do corte")
                feitos.append({"id": i, "edicao": ed, "ok": True})
            except Exception as ex:
                feitos.append({"id": i, "edicao": ed, "ok": False, "erro": str(ex)[:200]}); log(pid, f"FALHA #{i} {ed}: {ex}")
                for f in [p / f"corte_{i:02d}" / f"corte_{i:02d}_{ed}.mp4"] + list((p / "naked").glob(f"*{i:02d}*.mp4") if ed == "naked" else []): f.unlink(missing_ok=True)   # reprovado nao vira peca
        grava(pid, resultados=feitos); reunir(pid); limpar(pid); etapa(pid, "render", "ok", 100, f"{sum(1 for x in feitos if x['ok'])}/{len(feitos)} peças prontas")
    except Exception as ex:
        log(pid, "ERRO: " + str(ex)); grava(pid, erro=str(ex)); etapa(pid, "render", "erro", None, str(ex)[:200])

def reunir(pid):
    """Junta todos os cortes finais numa pasta so (cortes_prontos), sem subpasta por corte."""
    p = pasta(pid); out = p / "cortes_prontos"; out.mkdir(exist_ok=True)
    for f in list(p.glob("corte_*/corte_*_*.mp4")) + (list((p / "naked").glob("*.mp4")) if (p / "naked").exists() else []):
        shutil.move(str(f), out / f.name)

def encerrar(pid):
    """Depois de salvar: apaga a pasta de trabalho e a copia do upload. Nunca toca no video bruto de origem."""
    p = pasta(pid); e = estado(pid) or {}
    if p and p.parent == TRAB: shutil.rmtree(p, ignore_errors=True)   # o link simbolico some, o alvo nao
    a = e.get("arquivo")
    if a and Path(a).parent == UP: Path(a).unlink(missing_ok=True)
    with LOCK: i = indice(); i.pop(pid, None); js(IDX, i)

def arquivos(pid):
    """Pecas finais, todas na pasta cortes_prontos."""
    p = pasta(pid); out = []
    for f in sorted((p / "cortes_prontos").glob("*.mp4")): out.append({"nome": f.name, "caminho": str(f.relative_to(p))})
    if out: return out
    for f in sorted(p.glob("corte_*/corte_*_*.mp4")): out.append({"nome": f.name, "caminho": str(f.relative_to(p))})
    for f in sorted((p / "naked").glob("*.mp4")) if (p / "naked").exists() else []: out.append({"nome": f.name, "caminho": str(f.relative_to(p))})
    return out

def limpar(pid):
    """Limpeza interna ao fim do render: intermediarios, caches e reprovados. Silenciosa (nao entra no log nem na tela). Preserva finais, fonte e dados pequenos."""
    try:
        p = pasta(pid); import shutil
        for d in p.glob("corte_*"):
            finais = {f.name for f in d.glob("corte_*_*.mp4")}
            for f in d.iterdir():
                if f.is_file() and f.suffix in (".mp4", ".wav", ".npy", ".mov", ".png", ".gif") and f.name not in finais: f.unlink(missing_ok=True)
                elif f.is_dir(): shutil.rmtree(f, ignore_errors=True)
        (p / "audio.wav").unlink(missing_ok=True)
        shutil.rmtree(p / "revisao_tela", ignore_errors=True)
        for c in HERE.rglob("__pycache__"): shutil.rmtree(c, ignore_errors=True)
        shutil.rmtree(HERE / "ui/exemplos/_tmp", ignore_errors=True)   # so as bases temporarias; os GIFs de exemplo em ui/exemplos/gifs sao PERMANENTES e nunca entram na limpeza
    except Exception: pass

def escolher_pasta():
    """Caixa nativa do sistema (Finder no macOS, Explorer no Windows). Devolve o caminho ou None se cancelou."""
    if sys.platform == "darwin":
        cmd = ["osascript", "-e", 'tell application "System Events" to activate', "-e", 'POSIX path of (choose folder with prompt "Onde você quer salvar os cortes?")']
    elif sys.platform.startswith("win"):
        ps = "Add-Type -AssemblyName System.Windows.Forms; $f=New-Object System.Windows.Forms.FolderBrowserDialog; $f.Description='Onde você quer salvar os cortes?'; $f.ShowNewFolderButton=$true; if($f.ShowDialog() -eq 'OK'){[Console]::OutputEncoding=[Text.Encoding]::UTF8; $f.SelectedPath}"
        cmd = ["powershell", "-NoProfile", "-STA", "-Command", ps]
    else:
        cmd = ["zenity", "--file-selection", "--directory", "--title=Onde você quer salvar os cortes?"]
    try: r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    except Exception: return None
    out = r.stdout.strip()
    return out if r.returncode == 0 and out else None

def salvar(pid, destino):
    d = Path(destino).expanduser()
    if not d.is_dir(): raise ValueError("pasta inexistente")
    p = pasta(pid); n = 0
    for a in arquivos(pid):
        src = p / a["caminho"]; dst = d / src.name; k = 2
        while dst.exists(): dst = d / f"{src.stem} ({k}){src.suffix}"; k += 1
        shutil.copy2(src, dst)
        if dst.stat().st_size != src.stat().st_size: raise RuntimeError("copia incompleta: " + dst.name)
        n += 1
    grava(pid, salvo_em=str(d), salvos=n)
    if n: encerrar(pid)   # so apaga o trabalho depois de todas as copias conferidas
    return n

_EXLOCK = threading.Lock(); _EXRUN = set(); _PESADO = threading.Semaphore(2); _BASELOCK = {}
FONTES = {"Anton": "/Library/Fonts/Anton-Regular.ttf", "Archivo Black": "/Library/Fonts/ArchivoBlack-Regular.ttf", "Alfa Slab One": "/Library/Fonts/AlfaSlabOne-Regular.ttf", "DM Serif Display": "/Library/Fonts/DMSerifDisplay-Regular.ttf"}
def _slug(x): return re.sub(r"[^a-z0-9]+", "", x.lower())
def _paleta_info(pid):
    """(argumento --paleta do enfase, cor de destaque da legenda)"""
    if pid == "padrao": return "#c2412d,#ffd23f", "c2412d"
    caminhos.usar_vendor()
    from vtool import paleta
    for x in paleta.PRESETS:
        if x["id"] == pid: return pid, x["acentos"][0].lstrip("#").lower()
    return None, None
def _base_destaque(pid, fonte):
    """Quadro base com a palavra de destaque ATRAS do narrador (enfase.py real), cacheado por paleta+fonte; 540x960."""
    b = HERE / "ui/exemplos/_base"; out = HERE / "ui/exemplos/_tmp" / f"b_{pid}_{_slug(fonte)}.mp4"; out.parent.mkdir(exist_ok=True)
    if out.exists(): return out
    with _EXLOCK: lk = _BASELOCK.setdefault(out.name, threading.Lock())
    with lk:
        if out.exists(): return out
        pa, _ = _paleta_info(pid); full = out.with_suffix(".full.mp4")
        subprocess.run([PY, "scripts/enfase.py", str(b / "v4.mp4"), str(b / "a4.mp4"), str(b / "w.json"), str(b / "d.json"), str(full), "--paleta", pa, "--fonte", FONTES[fonte]], cwd=HERE, capture_output=True, timeout=300, env=ENV)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(full), "-an", "-vf", "scale=540:960", "-r", "25", str(out)], capture_output=True, timeout=120)
        full.unlink(missing_ok=True)
    return out if out.exists() else None
def _ok(f): return f.is_file() and f.stat().st_size > 1000   # GIF de 0 byte (geracao interrompida) nao conta como pronto
def _gerar(estilo, pid, fonte, dest):
    out = HERE / "ui/exemplos/gifs" / f"{estilo}_{pid}_{_slug(fonte) if dest else 'sem' + _slug(fonte)}.gif"
    if _ok(out): return out
    pa, hexc = _paleta_info(pid)
    if not hexc: return None
    with _PESADO:
        b = HERE / "ui/exemplos/_base"; tmp = out.with_suffix(".mp4")
        base = _base_destaque(pid, fonte) if dest else b / "base.mp4"
        if not base: return None
        sz = {"retro-typer": "0.85", "rolodex-flip": "0.7", "smoke-exit": "0.7"}.get(estilo, "1")
        subprocess.run(["node", "motor-legendas/scripts/render.js", str(base), str(b / "w.json"), estilo, "--hl", "#" + hexc, "--size", sz, *(["--font", fonte] if (not dest and fonte in FONTES) else []), "--out", str(tmp)], cwd=HERE, capture_output=True, timeout=300, env=ENV)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(tmp), "-vf", "fps=10,scale=216:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=64[p];[b][p]paletteuse=dither=bayer:bayer_scale=4", str(out)], capture_output=True, timeout=120)
        tmp.unlink(missing_ok=True)
    return out if _ok(out) else None
def _exemplo(estilo, pid, fonte, dest):
    """GIF real: enfase.py (palavra atras do narrador, na paleta e fonte) + motor de legendas; cache em ui/exemplos/gifs."""
    out = HERE / "ui/exemplos/gifs" / f"{estilo}_{pid}_{_slug(fonte) if dest else 'sem' + _slug(fonte)}.gif"
    if _ok(out): return out
    k = out.name
    with _EXLOCK:
        if k in _EXRUN: return None
        _EXRUN.add(k)
    def job():
        try: _gerar(estilo, pid, fonte, dest)
        except Exception: pass
        finally:
            with _EXLOCK: _EXRUN.discard(k)
    threading.Thread(target=job, daemon=True).start()
    return None
def _aquecer():
    for est in LEGENDAS:
        try: _exemplo(est, "padrao", "Anton", True)
        except Exception: pass

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def enviar(self, code, body, ct="application/json"):
        b = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code); self.send_header("Content-Type", ct + ("; charset=utf-8" if ct.startswith("text") or ct == "application/json" else "")); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def arquivo(self, f):
        f = Path(f)
        if not f.is_file(): return self.enviar(404, {"erro": "nao encontrado"})
        ct = {".html": "text/html", ".jpg": "image/jpeg", ".png": "image/png", ".mp4": "video/mp4", ".gif": "image/gif", ".js": "text/javascript", ".css": "text/css"}.get(f.suffix, "application/octet-stream")
        n = f.stat().st_size; ini, fim = 0, n - 1; rg = self.headers.get("Range")
        if rg and (m := re.match(r"bytes=(\d*)-(\d*)", rg)):
            if m.group(1): ini = int(m.group(1))
            if m.group(2): fim = min(int(m.group(2)), n - 1)
            self.send_response(206); self.send_header("Content-Range", f"bytes {ini}-{fim}/{n}")
        else: self.send_response(200)
        self.send_header("Content-Type", ct); self.send_header("Accept-Ranges", "bytes"); self.send_header("Content-Length", str(fim - ini + 1)); self.end_headers()
        with open(f, "rb") as fh:
            fh.seek(ini); resto = fim - ini + 1
            while resto > 0:
                b = fh.read(min(1 << 20, resto))
                if not b: break
                try: self.wfile.write(b)
                except Exception: break
                resto -= len(b)
    def do_GET(self):
        u = urllib.parse.urlparse(self.path); pt = urllib.parse.unquote(u.path)
        if pt == "/": return self.arquivo(HERE / "ui/index.html")
        if pt.startswith("/ui/"): return self.arquivo(HERE / pt[1:])
        if pt == "/api/exemplo":
            q = urllib.parse.parse_qs(u.query); est = (q.get("estilo") or [""])[0]; pid = re.sub(r"[^a-z0-9-]", "", (q.get("pal") or [""])[0]); fo = (q.get("fonte") or ["Anton"])[0]; dest = (q.get("d") or ["1"])[0] == "1"
            if est not in LEGENDAS or (fo not in FONTES and (dest or fo != 'padrao')) or _paleta_info(pid)[0] is None: return self.enviar(400, {"erro": "parametros"})
            f = _exemplo(est, pid, fo, dest)
            return self.arquivo(f) if f else self.enviar(202, {"pronto": False})
        if pt == "/api/ambiente":
            f = HERE / "ambiente_status.json"
            return self.enviar(200, json.load(open(f)) if f.exists() else {"faltam": [], "sem_verificacao": True})
        if pt == "/api/opcoes":
            caminhos.usar_vendor()
            from vtool import paleta
            pal = [{"id": "padrao", "nome": "Clássico (tarja vermelha)", "fundo": "#0b0f0d", "fundo2": "#1a0f0d", "tinta": "#ffffff", "acentos": ["#c2412d", "#ffd23f"]}] + [{"id": x["id"], "nome": x["nome"], "fundo": x["fundo"], "fundo2": x.get("fundo2", x["fundo"]), "tinta": x["tinta"], "acentos": x["acentos"]} for x in paleta.PRESETS]
            return self.enviar(200, {"edicoes": [{"id": k, "nome": v[0], "desc": v[1], "img": f"/ui/exemplos/edicao_{k}.jpg"} for k, v in EDICOES.items()],
                                     "legendas": [{"id": k, "desc": v, "img": f"/ui/exemplos/legenda_{k}.jpg"} for k, v in LEGENDAS.items()], "paletas": pal,
                                     "fontes": list(FONTES), "minimo": R["cortes"]["minimo_por_video"]})
        if pt == "/api/projetos":
            return self.enviar(200, [{k: (estado(i) or {}).get(k) for k in ("id", "nome", "cliente", "criado", "etapa_atual", "erro")} for i in indice()][::-1])
        m = re.match(r"/api/projetos/([^/]+)$", pt)
        if m:
            e = estado(m.group(1))
            if not e: return self.enviar(404, {"erro": "projeto"})
            lg = pasta(m.group(1)) / "log.txt"; e["log"] = lg.read_text().splitlines()[-25:] if lg.exists() else []; e["arquivos"] = arquivos(m.group(1)); return self.enviar(200, e)
        m = re.match(r"/api/revisao/([^/]+)$", pt)
        if m:
            p = pasta(m.group(1)); rev = jl(p / "revisao.json", []); ed = jl(p / "edits_ui.json", {}); sel = {c["id"]: c for c in jl(p / "selecionados.json", [])}
            sc = jl(p / "scores.json", {})
            return self.enviar(200, [{"id": d["id"], "nota": sel[d["id"]].get("rank"), "motivo": sel[d["id"]].get("motivo", ""), "dur": d["dur"], "trecho": (sel[d["id"]].get("text") or "")[:130], "criterios": (sc.get(str(d["id"])) or {}).get("criterios"), "risco": ((sc.get(str(d["id"])) or {}).get("risco", "") or ("Abre sem pausa antes da primeira palavra: o início pode ser reprovado no render." if sel[d["id"]].get("abre_sem_pausa") else "")), "video": f"/proj/{m.group(1)}/revisao_tela/corte_{d['id']:02d}.mp4",
                                      "linhas": [dict(l, texto_ed=ed.get(str(d["id"]), {}).get(str(l["n"]))) for l in d["linhas"]]} for d in rev])
        m = re.match(r"/proj/([^/]+)/(.+)$", pt)
        if m and pasta(m.group(1)):
            f = (pasta(m.group(1)) / m.group(2)).resolve()
            if str(f).startswith(str(pasta(m.group(1)).resolve())): return self.arquivo(f)
        self.enviar(404, {"erro": "?"})
    def do_POST(self):
        u = urllib.parse.urlparse(self.path); n = int(self.headers.get("Content-Length") or 0)
        if u.path == "/api/escolher-pasta": return self.enviar(200, {"pasta": escolher_pasta()})
        m = re.match(r"/api/salvar/([^/]+)$", u.path)
        if m:
            try: corpo = json.loads(self.rfile.read(n) or b"{}"); return self.enviar(200, {"ok": True, "n": salvar(m.group(1), corpo.get("destino", "")), "pasta": corpo.get("destino"), "encerrado": True})
            except Exception as ex: return self.enviar(400, {"erro": str(ex)})
        if u.path == "/api/upload":
            nome = re.sub(r"[^\w.\- ]", "_", urllib.parse.parse_qs(u.query).get("nome", ["video.mp4"])[0]); f = UP / (time.strftime("%H%M%S_") + nome)
            with open(f, "wb") as fh:
                resto = n
                while resto > 0:
                    b = self.rfile.read(min(1 << 20, resto)); fh.write(b); resto -= len(b)
            return self.enviar(200, {"arquivo": str(f)})
        d = json.loads(self.rfile.read(n) or b"{}")
        if u.path == "/api/projetos":
            if not (d.get("link") or d.get("arquivo")): return self.enviar(400, {"erro": "informe um arquivo ou link"})
            if not (d.get("paleta") or d.get("cor")): return self.enviar(400, {"erro": "escolha a paleta"})
            return self.enviar(200, {"id": criar(d)})
        m = re.match(r"/api/revisao/([^/]+)$", u.path)
        if m:
            pid = m.group(1); p = pasta(pid); js(p / "edits_ui.json", d.get("edits", {}))
            if d.get("aprovar"):
                ids = [int(i) for i in d.get("ids", [])]
                if not ids: return self.enviar(400, {"erro": "escolha ao menos um corte"})
                rodar(pid, [PY, CLI, "apply", "--proj", p, "--edits", p / "edits_ui.json", "--approve", "--ids"] + [str(i) for i in ids])
                grava(pid, erro=None, escolhidos=ids); threading.Thread(target=render_job, args=(pid, ids), daemon=True).start()
            return self.enviar(200, {"ok": True})
        self.enviar(404, {"erro": "?"})

if __name__ == "__main__":
    porta = int(sys.argv[1]) if len(sys.argv) > 1 else 8766
    threading.Thread(target=_aquecer, daemon=True).start()
    print(f"CineLabs-Cortes em http://127.0.0.1:{porta}"); ThreadingHTTPServer(("127.0.0.1", porta), H).serve_forever()
