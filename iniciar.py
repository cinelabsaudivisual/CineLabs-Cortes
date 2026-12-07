#!/usr/bin/env python3
"""CineLabs-Cortes: ponto de entrada unico (macOS, Windows, Linux). Funciona com o Python do sistema, sem nada instalado antes.
Ordem: 1) ponytail primeiro  2) ambiente (instala o que faltar)  3) skills obrigatorias (baixa e liga)  4) self-evolution (atualiza do GitHub)
5) servidor + abre a interface no navegador.   Flags: --sem-abrir  --verificar (so confere)  --sem-atualizar"""
import json, os, subprocess, sys, time, urllib.request, webbrowser
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "scripts")); sys.dont_write_bytecode = True
import ambiente, skills_mgr
PORTA = int(os.environ.get("CORTES_PORTA", 8766)); URL = f"http://127.0.0.1:{PORTA}/"
ARGS = set(sys.argv[1:])
def falar(m): print(m, flush=True)


def servidor_no_ar():
    try: return urllib.request.urlopen(URL, timeout=2).status == 200
    except Exception: return False


def atualizar_python():
    """pip -U com retorno ao estado anterior se as bibliotecas quebrarem."""
    py = ambiente.venv_py()
    if not py: return "sem .venv"
    antes = ambiente.run([py, "-m", "pip", "freeze"], 120).stdout
    ambiente.run([py, "-m", "pip", "install", "-q", "-U", "-r", HERE / "requirements.txt"], 900)
    if ambiente.v_venv()[0]: return "bibliotecas atualizadas e conferidas"
    (HERE / ".venv" / "freeze.antes").write_text(antes); ambiente.run([py, "-m", "pip", "install", "-q", "-r", HERE / ".venv" / "freeze.antes"], 1800)
    return "atualizacao quebrou as bibliotecas; voltei ao estado anterior" if ambiente.v_venv()[0] else "bibliotecas com problema"


def atualizar_yt_dlp():
    import shutil
    if shutil.which("brew") and shutil.which("yt-dlp"): ambiente.run(["brew", "upgrade", "yt-dlp"], 300); return "yt-dlp conferido (brew)"
    if ambiente.SO == "Windows" and shutil.which("winget"): ambiente.run(["winget", "upgrade", "--id", "yt-dlp.yt-dlp", "--silent"], 300); return "yt-dlp conferido (winget)"
    return "yt-dlp: atualize pelo seu gerenciador"


def main():
    falar("CineLabs-Cortes\n\n[PARA A IA] Primeira acao, antes de qualquer coisa: ativar a skill `ponytail`. Depois `CineLabs-Cortes`, `virality`, `ig-virais`, `hook-writer`, `captions-and-clipping`.\n")
    falar("1/4 Ambiente"); amb = ambiente.verificar(instalar="--verificar" not in ARGS, falar=falar)
    falar("2/4 Skills obrigatorias")
    if "--verificar" not in ARGS: skills_mgr.ligar_ferramenta(falar)
    sk = skills_mgr.conferir(instalar="--verificar" not in ARGS, falar=falar)
    atu = []
    if "--sem-atualizar" not in ARGS and "--verificar" not in ARGS:
        falar("3/4 Atualizacoes (self-evolution)")
        atu = skills_mgr.atualizar(falar)
        for fn in (atualizar_python, atualizar_yt_dlp):
            try: m = fn()
            except Exception as e: m = f"falhou: {e}"
            falar(f"  {m}"); atu.append({"repo": fn.__name__, "resultado": m})
        amb = ambiente.verificar(instalar=False, falar=lambda *_: None)   # confere de novo depois de atualizar
    faltam = [a["item"] for a in amb if a["obrigatorio"] and not a["ok"]] + ["skill " + s["skill"] for s in sk if s["obrigatoria"] and not s["ok"]]
    (HERE / "ambiente_status.json").write_text(json.dumps({"quando": time.strftime("%Y-%m-%d %H:%M:%S"), "itens": amb, "skills": sk, "atualizacoes": atu, "faltam": faltam}, ensure_ascii=False, indent=1))
    if faltam: falar("\nATENCAO, falta: " + "; ".join(faltam) + ". A interface mostra o aviso; veja ambiente_status.json.")
    else: falar("\nTudo pronto: ambiente e skills 100%.")
    if "--verificar" in ARGS: return 1 if faltam else 0
    falar("4/4 Interface")
    if not servidor_no_ar():
        py = ambiente.venv_py() or sys.executable
        log = open(HERE / "servidor.log", "ab")
        kw = {"creationflags": 0x00000008 | 0x00000200} if os.name == "nt" else {"start_new_session": True}
        subprocess.Popen([str(py), str(HERE / "scripts" / "servidor.py"), str(PORTA)], cwd=HERE, stdout=log, stderr=log, env=dict(os.environ, KMP_DUPLICATE_LIB_OK="TRUE"), **kw)
        for _ in range(40):
            if servidor_no_ar(): break
            time.sleep(0.5)
    if "--sem-abrir" not in ARGS and servidor_no_ar(): webbrowser.open(URL)
    falar(f"Interface: {URL}" if servidor_no_ar() else "Servidor nao subiu: veja servidor.log")
    return 0 if servidor_no_ar() else 1


if __name__ == "__main__": sys.exit(main())
