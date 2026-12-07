#!/usr/bin/env python3
"""Skills obrigatorias da CineLabs-Cortes: confere, baixa do GitHub, liga em cada IA e atualiza (self-evolution).
Fonte da verdade: skills.json. Skills do GitHub ficam em skills-externas/ e sao ligadas (link) nas pastas de skills de cada IA."""
import json, os, shutil, subprocess, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent.parent
MANIFESTO = json.load(open(HERE / "skills.json"))
EXT = HERE / "skills-externas"
NOME_FERRAMENTA = MANIFESTO["ferramenta"]["nome"]


def git(args, cwd, timeout=120):
    try: return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, timeout=timeout)
    except Exception as e: return subprocess.CompletedProcess(args, 127, "", str(e))


def pastas_ia():
    """Pastas de skills das IAs presentes (Claude sempre; Codex e outras so se ja existem)."""
    h = Path.home(); out = [h / ".claude" / "skills"]
    out += [d for d in (h / ".codex" / "skills", h / ".agents" / "skills", h / ".gemini" / "skills") if d.is_dir()]
    for d in out: d.mkdir(parents=True, exist_ok=True)
    return out


def ligar(origem, destino):
    """Link simbolico; no Windows sem permissao, copia."""
    try:
        if destino.is_symlink() or destino.exists(): return
        destino.symlink_to(origem, target_is_directory=True)
    except OSError:
        shutil.copytree(origem, destino, dirs_exist_ok=True)


def exato(pasta, nome):
    """Caminho existente com o nome exato (sistemas de arquivos que ignoram maiuscula escondem erro de grafia)."""
    return (pasta / nome) if nome in os.listdir(pasta) else None


def origem_da_skill(s):
    if s.get("incluida"): return HERE / s["incluida"]
    for d in pastas_ia():   # reaproveita instalacao existente (ex.: clone que ja esta na maquina)
        e = exato(d, s["nome"])
        if e and (e / "SKILL.md").exists(): return e.resolve()
    clone = EXT / s["repo"].rstrip("/").split("/")[-1]
    if not clone.exists():
        EXT.mkdir(exist_ok=True); git(["clone", "--depth", "1", s["repo"], str(clone)], HERE, 600)
    p = clone / s["subdir"]
    return p if (p / "SKILL.md").exists() else None


def conferir(instalar=True, falar=print):
    """Cada skill obrigatoria tem de existir em cada pasta de IA. Devolve lista de {skill, ok, detalhe}."""
    res = []
    for s in sorted(MANIFESTO["skills"], key=lambda x: x.get("ordem", 9)):
        faltando = [d for d in pastas_ia() if not (exato(d, s["nome"]) and (d / s["nome"] / "SKILL.md").exists())]
        if faltando and instalar:
            falar(f"  baixando/ligando skill: {s['nome']} ...")
            o = origem_da_skill(s)
            if o:
                for d in faltando: ligar(o, d / s["nome"])
            faltando = [d for d in pastas_ia() if not (exato(d, s["nome"]) and (d / s["nome"] / "SKILL.md").exists())]
        ok = not faltando
        det = "instalada" if ok else "FALTA em " + ", ".join(str(d.parent) for d in faltando)
        falar(f"  [{'ok' if ok else 'FALTA'}] skill {s['nome']}: {det}")
        res.append({"skill": s["nome"], "ok": ok, "detalhe": det, "obrigatoria": s.get("obrigatoria", True)})
    return res


def ligar_ferramenta(falar=print):
    """A skill da propria ferramenta, com o nome exato CineLabs-Cortes, em todas as IAs."""
    for d in pastas_ia():
        for antigo in os.listdir(d):
            if antigo.lower() == NOME_FERRAMENTA.lower() and antigo != NOME_FERRAMENTA:
                p = d / antigo
                if p.is_symlink(): p.unlink()   # so remove o link de grafia antiga, nunca uma pasta real
        ligar(HERE, d / NOME_FERRAMENTA)
        falar(f"  [ok] skill {NOME_FERRAMENTA} ligada em {d}")


def repos_para_atualizar():
    vistos, out = set(), []
    def add(p):
        r = git(["rev-parse", "--show-toplevel"], p, 20)
        t = r.stdout.strip() if r.returncode == 0 else None
        if t and t not in vistos: vistos.add(t); out.append(t)
    for s in MANIFESTO["skills"]:
        if s.get("incluida"): continue
        for d in pastas_ia():
            e = exato(d, s["nome"])
            if e and e.exists(): add(e.resolve())
        c = EXT / s["repo"].rstrip("/").split("/")[-1]
        if c.exists(): add(c)
    if (HERE / "matting" / "RobustVideoMatting" / ".git").exists(): add(HERE / "matting" / "RobustVideoMatting")
    if (HERE / ".git").exists(): add(HERE)
    return out


def atualizar(falar=print):
    """Puxa a versao mais recente de cada repositorio. Sem rede ou com mudanca local, avisa e segue."""
    res = []
    for t in repos_para_atualizar():
        antes = git(["rev-parse", "HEAD"], t, 20).stdout.strip()
        r = git(["pull", "--ff-only", "--quiet"], t, 90)
        depois = git(["rev-parse", "HEAD"], t, 20).stdout.strip()
        est = "atualizado" if (r.returncode == 0 and antes != depois) else ("ja na ultima versao" if r.returncode == 0 else "nao atualizou: " + (r.stderr.strip().splitlines() or ["sem rede"])[-1][:100])
        falar(f"  [{est.split(':')[0]}] {Path(t).name}")
        res.append({"repo": Path(t).name, "resultado": est})
    return res + sincronizar_copias(falar)


def _igual(a, b):
    import filecmp
    d = filecmp.dircmp(a, b)
    return not (d.left_only or d.right_only or d.diff_files) and all(_igual(Path(a) / x, Path(b) / x) for x in d.common_dirs)


def sincronizar_copias(falar=print):
    """Skill instalada como pasta comum (nao link nem repo git) nunca se atualizaria sozinha: compara com o GitHub e copia por cima."""
    res = []
    for s in MANIFESTO["skills"]:
        if s.get("incluida"): continue
        for d in pastas_ia():
            e = exato(d, s["nome"])
            if not e or e.is_symlink() or (e / ".git").exists(): continue
            clone = EXT / s["repo"].rstrip("/").split("/")[-1]
            if not clone.exists(): EXT.mkdir(exist_ok=True); git(["clone", "--depth", "1", s["repo"], str(clone)], HERE, 600)
            else: git(["pull", "--ff-only", "--quiet"], clone, 90)
            src = clone / s["subdir"]
            if src.is_dir() and not _igual(src, e):
                shutil.copytree(src, e, dirs_exist_ok=True); falar(f"  [sincronizado] {s['nome']} em {d.parent.name}"); res.append({"repo": s["nome"] + "@" + d.parent.name, "resultado": "sincronizado com o GitHub"})
    return res


if __name__ == "__main__":
    ligar_ferramenta(); r = conferir(); atualizar()
    sys.exit(0 if all(x["ok"] for x in r) else 1)
