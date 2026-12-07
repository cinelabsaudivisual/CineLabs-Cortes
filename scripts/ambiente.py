#!/usr/bin/env python3
"""Verifica e instala tudo que a CineLabs-Cortes precisa para funcionar (macOS, Windows, Linux).
Uso: ambiente.py [--verificar] [--json]   (sem flag: verifica e instala o que faltar)
Cada item tem: verificar() -> (ok, detalhe) e instalar() -> bool. Nada que custe dinheiro. Falha de rede nunca derruba o resto."""
import json, os, platform, re, shutil, subprocess, sys, urllib.request, venv
from pathlib import Path
HERE = Path(__file__).resolve().parent.parent
SO = platform.system()  # Darwin | Windows | Linux
CACHE = Path.home() / ".cache"
WHISPER_MODEL = CACHE / "whisper" / "ggml-small.bin"
MODEL_URL = "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small.bin"
RVM_REPO = "https://github.com/PeterL1n/RobustVideoMatting"
RVM_PESO = RVM_REPO + "/releases/download/v1.0.0/rvm_mobilenetv3.pth"
MAT = HERE / "matting"
VENV = HERE / ".venv"


def run(cmd, timeout=900, cwd=None):
    try:
        return subprocess.run([str(c) for c in cmd], capture_output=True, text=True, timeout=timeout, cwd=cwd)
    except Exception as e:  # ausente, timeout...
        return subprocess.CompletedProcess(cmd, 127, "", str(e))


def venv_py():
    return next((p for p in (VENV / "bin" / "python", VENV / "Scripts" / "python.exe") if p.exists()), None)


def baixar(url, dest, minimo=0):
    dest = Path(dest); dest.parent.mkdir(parents=True, exist_ok=True); tmp = dest.with_suffix(dest.suffix + ".part")
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "CineLabs-Cortes"}), timeout=60) as r, open(tmp, "wb") as f:
            shutil.copyfileobj(r, f, 1 << 20)
        if tmp.stat().st_size < minimo: raise OSError("download incompleto")
        tmp.replace(dest); return True
    except Exception as e:
        tmp.unlink(missing_ok=True); print(f"   falha ao baixar {url}: {e}"); return False


def pacote(mac=None, win=None):
    """Instala via gerenciador do sistema. Linux pede sudo, entao so avisa."""
    if SO == "Darwin" and mac and shutil.which("brew"): return run(["brew", "install", mac], 1800).returncode == 0
    if SO == "Windows" and win and shutil.which("winget"):
        return run(["winget", "install", "--id", win, "-e", "--silent", "--accept-source-agreements", "--accept-package-agreements"], 1800).returncode == 0
    return False


# ---------------------------------------------------------------- verificacoes
def v_python():
    ok = sys.version_info >= (3, 10); return ok, platform.python_version()


def v_venv():
    py = venv_py()
    if not py: return False, ".venv ausente"
    r = run([py, "-c", "import numpy, cv2, mediapipe, PIL, torch, torchvision; print('ok')"], 120)
    return r.stdout.strip() == "ok", ("bibliotecas completas" if r.stdout.strip() == "ok" else (r.stderr.strip().splitlines() or ["bibliotecas faltando"])[-1][:120])


def i_venv():
    if not venv_py(): venv.EnvBuilder(with_pip=True, clear=False).create(VENV)
    py = venv_py()
    run([py, "-m", "pip", "install", "-q", "--upgrade", "pip"], 600)
    r = run([py, "-m", "pip", "install", "-q", "-r", HERE / "requirements.txt"], 3600)
    if r.returncode: print("   pip:", r.stderr.strip()[-300:])
    return r.returncode == 0


def v_ffmpeg():
    if not (shutil.which("ffmpeg") and shutil.which("ffprobe")): return False, "ffmpeg/ffprobe ausentes"
    f = run(["ffmpeg", "-hide_banner", "-filters"], 30).stdout
    falta = [x for x in ("loudnorm", "scale", "overlay") if x not in f]
    return (not falta), ("ok" if not falta else "faltam filtros: " + ",".join(falta))


def i_ffmpeg(): return pacote("ffmpeg", "Gyan.FFmpeg")


def v_node():
    r = run(["node", "-v"], 20); m = re.match(r"v(\d+)", r.stdout.strip())
    return bool(m and int(m.group(1)) >= 18), r.stdout.strip() or "node ausente"


def i_node(): return pacote("node", "OpenJS.NodeJS.LTS")


def v_npm():
    p = HERE / "motor-legendas" / "node_modules" / "puppeteer-core" / "package.json"
    return p.exists() and not (HERE / "motor-legendas" / "node_modules").is_symlink(), ("puppeteer-core instalado" if p.exists() else "puppeteer-core ausente")


def i_npm():
    nm = HERE / "motor-legendas" / "node_modules"
    if nm.is_symlink(): nm.unlink()   # link para pasta de fora da ferramenta nao viaja no ZIP
    return run(["npm", "install", "--no-audit", "--no-fund"], 900, HERE / "motor-legendas").returncode == 0


def v_whisper():
    if not shutil.which("whisper-cli"): return False, "whisper-cli ausente"
    ok = WHISPER_MODEL.exists() and WHISPER_MODEL.stat().st_size > 400_000_000
    return ok, ("whisper-cli + modelo small" if ok else "modelo ggml-small.bin ausente")


def i_whisper():
    if not shutil.which("whisper-cli"): pacote("whisper-cpp", None)
    if not shutil.which("whisper-cli") and SO == "Windows": instalar_whisper_windows()
    if not WHISPER_MODEL.exists() or WHISPER_MODEL.stat().st_size < 400_000_000: baixar(MODEL_URL, WHISPER_MODEL, 400_000_000)
    return v_whisper()[0]


def instalar_whisper_windows():
    """Binario oficial do whisper.cpp; nao testado em Windows real."""
    try:
        rel = json.load(urllib.request.urlopen("https://api.github.com/repos/ggml-org/whisper.cpp/releases/latest", timeout=30))
        url = next(a["browser_download_url"] for a in rel["assets"] if a["name"] == "whisper-bin-x64.zip")
        z = HERE / "bin" / "whisper.zip"
        if baixar(url, z):
            import zipfile; zipfile.ZipFile(z).extractall(HERE / "bin"); z.unlink()
            exe = next((HERE / "bin").rglob("whisper-cli.exe"), None)
            if exe: os.environ["PATH"] = str(exe.parent) + os.pathsep + os.environ["PATH"]; (HERE / "bin" / "PATH.txt").write_text(str(exe.parent))
    except Exception as e: print("   whisper (Windows):", e)


def v_ytdlp(): return bool(shutil.which("yt-dlp")), (shutil.which("yt-dlp") or "yt-dlp ausente")
def i_ytdlp(): return pacote("yt-dlp", "yt-dlp.yt-dlp")


def _chrome():
    sys.path.insert(0, str(HERE / "scripts")); import caminhos
    if os.environ.get("CHROME_PATH") and Path(os.environ["CHROME_PATH"]).exists(): return os.environ["CHROME_PATH"]
    if caminhos.chrome_env(): return caminhos.chrome_env()["CHROME_PATH"]
    pf = [os.environ.get(k) for k in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")]
    fixos = ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge", "/Applications/Chromium.app/Contents/MacOS/Chromium",
             "/usr/bin/google-chrome", "/usr/bin/google-chrome-stable", "/usr/bin/chromium", "/usr/bin/chromium-browser", "/snap/bin/chromium"]
    fixos += [str(Path(p) / s) for p in pf if p for s in ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe")]
    return next((c for c in fixos if Path(c).exists()), None)


def v_chrome(): c = _chrome(); return bool(c), (c or "Chrome/Edge/Chromium ausente")


def i_chrome():
    r = run(["npx", "--yes", "@puppeteer/browsers", "install", "chrome@stable", "--path", CACHE / "puppeteer"], 1800)
    return r.returncode == 0


def v_rvm():
    ok = (MAT / "RobustVideoMatting" / "model").is_dir() and (MAT / "pesos" / "rvm_mobilenetv3.pth").exists() and (MAT / "rvm_video.py").exists()
    return ok, ("recorte RobustVideoMatting pronto" if ok else "RobustVideoMatting ou pesos ausentes")


def i_rvm():
    if not (MAT / "RobustVideoMatting" / "model").is_dir():
        shutil.rmtree(MAT / "RobustVideoMatting", ignore_errors=True)
        run(["git", "clone", "--depth", "1", RVM_REPO, MAT / "RobustVideoMatting"], 600)
    if not (MAT / "pesos" / "rvm_mobilenetv3.pth").exists(): baixar(RVM_PESO, MAT / "pesos" / "rvm_mobilenetv3.pth", 10_000_000)
    return v_rvm()[0]


def v_claude():
    c = shutil.which("claude"); return bool(c), (c or "CLI do Claude ausente (notas virais e gramatica)")


def i_claude():
    print("   o CLI do Claude precisa de login seu: instale em https://claude.com/claude-code e rode `claude` uma vez.")
    return False


# nome, obrigatorio, verificar, instalar
ITENS = [("Python 3.10+", True, v_python, None), ("Bibliotecas Python (.venv)", True, v_venv, i_venv), ("FFmpeg", True, v_ffmpeg, i_ffmpeg),
         ("Node 18+", True, v_node, i_node), ("Motor de legendas (npm)", True, v_npm, i_npm), ("Whisper + modelo", True, v_whisper, i_whisper),
         ("yt-dlp (links do YouTube)", True, v_ytdlp, i_ytdlp), ("Chrome/Edge/Chromium", True, v_chrome, i_chrome),
         ("Recorte da pessoa (RobustVideoMatting)", True, v_rvm, i_rvm), ("CLI do Claude", True, v_claude, i_claude)]


def verificar(instalar=True, falar=print):
    """Devolve lista de {item, ok, detalhe, obrigatorio}. Tenta instalar o que falta (uma vez) e confere de novo."""
    out = []
    ordem = list(ITENS)
    for nome, obrig, ver, ins in ordem:
        ok, det = ver()
        if not ok and instalar and ins:
            falar(f"  instalando: {nome} ...")
            try: ins()
            except Exception as e: falar(f"   erro: {e}")
            ok, det = ver()
        falar(f"  [{'ok' if ok else 'FALTA'}] {nome}: {det}")
        out.append({"item": nome, "ok": ok, "detalhe": det, "obrigatorio": obrig})
    return out


if __name__ == "__main__":
    res = verificar(instalar="--verificar" not in sys.argv)
    if "--json" in sys.argv: print(json.dumps(res, ensure_ascii=False))
    sys.exit(0 if all(r["ok"] for r in res if r["obrigatorio"]) else 1)
