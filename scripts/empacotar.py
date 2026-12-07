#!/usr/bin/env python3
"""Gera dist/CineLabs-Cortes.zip para instalar em outra maquina. Nao leva: .venv, node_modules, clones (skills-externas, RobustVideoMatting, pesos),
trabalho/uploads/projetos (uso), glossarios de clientes, logs, status, caches. Leva: codigo, UI, GIFs de exemplo, modelos do MediaPipe, skills incluidas."""
import json, os, sys, zipfile
from pathlib import Path
HERE = Path(__file__).resolve().parent.parent
RAIZ = "CineLabs-Cortes"
FORA_TOPO = {".venv", "skills-externas", "trabalho", "uploads", "exemplos", "dist", ".git", "bin", "glossarios"}   # so na raiz (ui/exemplos fica)
FORA_DIR = {"node_modules", "__pycache__", "_tmp", "pesos", "RobustVideoMatting", ".git"}
FORA_ARQ = {".DS_Store", "servidor.log", "ambiente_status.json", "projetos_index.json", "preflight.json", "freeze.antes"}
VAZIAS = ["trabalho", "uploads", "exemplos", "glossarios"]
EXEC = (".command", ".sh")


def incluir(p):
    rel = p.relative_to(HERE)
    if p.is_symlink() or p.name in FORA_ARQ or p.suffix in (".part", ".pyc", ".log"): return False
    if rel.parts[0] in FORA_TOPO or any(x in FORA_DIR for x in rel.parts[:-1]): return False   # glossarios sao de clientes
    return True


def main():
    out = HERE / "dist" / f"{RAIZ}.zip"; out.parent.mkdir(exist_ok=True); out.unlink(missing_ok=True)
    n = 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for p in sorted(HERE.rglob("*")):
            if p.is_dir() or not incluir(p): continue
            zi = zipfile.ZipInfo.from_file(p, f"{RAIZ}/{p.relative_to(HERE).as_posix()}")
            zi.compress_type = zipfile.ZIP_STORED if p.suffix == ".gif" else zipfile.ZIP_DEFLATED   # GIF ja e comprimido
            if p.suffix in EXEC: zi.external_attr = 0o100755 << 16
            z.writestr(zi, p.read_bytes()); n += 1
        z.writestr(f"{RAIZ}/projetos_index.json", "{}")
        for d in VAZIAS: z.writestr(f"{RAIZ}/{d}/.gitkeep", "")
    print(f"{out}  {out.stat().st_size / 1e6:.0f} MB  {n} arquivos")


if __name__ == "__main__": main()
