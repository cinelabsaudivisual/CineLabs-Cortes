"""Caminhos da ferramenta, iguais em qualquer maquina (macOS, Windows, Linux). Nada fixo do computador de quem criou."""
import os, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent.parent
VENDOR = HERE / "vendor" / "vtool"          # palavra.py e paleta.py (paletas e encaixe da palavra de destaque), copia propria
MATTING = HERE / "matting"                   # rvm_video.py + RobustVideoMatting (clonado) + pesos, preparados por ambiente.py
VENV = HERE / ".venv"
PY = str(next((p for p in (VENV / "bin" / "python", VENV / "Scripts" / "python.exe") if p.exists()), Path(sys.executable)))
def usar_vendor():
    sys.dont_write_bytecode = True
    if str(VENDOR) not in sys.path: sys.path.insert(0, str(VENDOR))
def chrome_env():
    """Variavel CHROME_PATH so se houver um Chrome do puppeteer; senao o render.js procura Chrome/Edge/Chromium sozinho."""
    if os.environ.get("CHROME_PATH"): return {}
    for g in ("*/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing", "*/chrome-mac-x64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing", "*/chrome-linux64/chrome", "*/chrome-win64/chrome.exe"):
        c = sorted((Path.home() / ".cache/puppeteer/chrome").glob(g))
        if c: return {"CHROME_PATH": str(c[-1])}
    return {}
