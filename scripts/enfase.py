#!/usr/bin/env python3
"""Palavra de destaque ATRAS do narrador + zoom in/zoom out de enfase.

As regras e o encaixe da palavra vem da CineLabs, LIDOS em tempo de execucao (nada copiado, nada gravado la):
  vtool/palavra.py  -> encaixar(): 30 a 55% da palavra coberta e a PIOR letra com >= 30% visivel
  vtool/paleta.py   -> resolver(): paletas presets / cores do usuario com crivo estetico
  Matting/rvm_video.py (RobustVideoMatting) -> recorte da pessoa (feito em cortes.py)

Uso: enfase.py V.mp4 ALFA.mp4 PALAVRAS.json DESTAQUES.json SAIDA.mp4 [--fonte f.ttf] [--paleta id|#hex,#hex] [--log x.json]
  V.mp4       video vertical 1080x1920 (saida do reframe)
  ALFA.mp4    matte da pessoa em tons de cinza (qualquer tamanho; e ampliado para 1080x1920)
  DESTAQUES   [{"texto":"INCLUSAO","de":s,"ate":s}]  (tempo relativo ao corte); vazio -> escolha automatica
"""
import argparse, hashlib, json, subprocess, sys
from pathlib import Path
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.dont_write_bytecode = True                      # nao deixar __pycache__ dentro da CineLabs
sys.path.insert(0, str(Path(__file__).resolve().parent)); import caminhos; caminhos.usar_vendor(); CINELABS = str(caminhos.VENDOR)
from vtool import palavra as PAL, paleta as PALETA   # leitura apenas

HERE = Path(__file__).resolve().parent.parent
R = json.load(open(HERE / "regras.json"))
W, H = 1080, 1920

ap = argparse.ArgumentParser()
ap.add_argument("v"); ap.add_argument("alfa"); ap.add_argument("palavras"); ap.add_argument("destaques"); ap.add_argument("out")
ap.add_argument("--so-medir", action="store_true", help="so testa o encaixe de cada palavra e grava o log (sem compor o video)")
ap.add_argument("--fonte", default=R["enfase"]["fonte"]); ap.add_argument("--paleta", default=R["enfase"]["paleta"])
ap.add_argument("--log"); ap.add_argument("--cortes", help="reenquadro.json: destaque nao pode atravessar corte de camera")
a = ap.parse_args()

# ---------------------------------------------------------------- paleta (CineLabs)
if a.paleta.startswith("#"):
    cores = a.paleta.split(","); pal = PALETA.de_usuario(cores)
    pal = pal[0] if isinstance(pal, tuple) else pal
else:
    pal = PALETA.resolver(a.paleta)[0]
COR = pal["acentos"][0].lstrip("#"); COR = tuple(int(COR[i:i + 2], 16) for i in (0, 2, 4))   # RGB
cfg = R["enfase"]
SZ = R["safe_zones"]["universal"]
BOX = (SZ["esquerda"], SZ["topo"], W - SZ["direita"], H - SZ["base"])

# ---------------------------------------------------------------- entrada
cap = cv2.VideoCapture(a.v); fps = cap.get(5); N = int(cap.get(7))
alp = cv2.VideoCapture(a.alfa)


def alfa_em(t):
    alp.set(cv2.CAP_PROP_POS_FRAMES, int(t * fps)); ok, f = alp.read()
    if not ok: return None
    g = f[:, :, 0] if f.ndim == 3 else f
    return cv2.resize(g, (W, H), interpolation=cv2.INTER_CUBIC)


words = json.load(open(a.palavras))
dest = json.load(open(a.destaques)) if Path(a.destaques).exists() else []
if not dest:   # escolha automatica: palavra-chave (k) com 6+ letras, espacada >= 7 s, no maximo 1 a cada 8 s
    import re, unicodedata
    last, dur = -99, N / fps
    for w in words:
        t = w["s"]
        txt = re.sub(r"[^\wÀ-ú]", "", w["w"])
        if w.get("k") and len(txt) >= 6 and t - last >= cfg["espaco_min_s"] and t > 1.0 and t + cfg["duracao_s"] < dur - 0.5:
            dest.append({"texto": txt.upper(), "de": round(t, 2), "ate": round(t + cfg["duracao_s"], 2)}); last = t
        if len(dest) >= int(dur // cfg["max_a_cada_s"]): break

LEAD = cfg.get("lead_s", 0.10)   # palavra atras entra um pouco antes da fala (mesma antecipacao da legenda)
for d in dest: d["de"] = round(max(0, d["de"] - LEAD), 2); d["ate"] = round(d["ate"] - LEAD, 2)

cortes_s = [c / fps for c in json.load(open(a.cortes)).get("cortes_de_camera", [])] if a.cortes and Path(a.cortes).exists() else []
dest_ok = []
for d in dest:
    if any(d["de"] - 0.3 <= c <= d["ate"] + 0.1 for c in cortes_s):
        print(f"  DESCARTADA {d['texto']}: atravessaria corte de camera")
    else:
        dest_ok.append(d)
dest = dest_ok

# ---------------------------------------------------------------- encaixe pela regra da CineLabs

def encaixar_largo(txt, fonte, alfas, largura, cys):
    """Palavra que PREENCHE a largura da safe zone (nao so a altura), com as MESMAS portas da CineLabs: 30 a 55% coberta em todos
    os instantes e pior letra >= 30% visivel. Alarga (kx ate cfg.kx_max) em vez de estreitar. Devolve None se nao houver posicao valida."""
    from PIL import ImageFont
    f200 = ImageFont.truetype(fonte, 200).getlength(txt)
    tam = min(cfg["tam_max"], int(200 * largura / f200))
    larg_nat = f200 * tam / 200
    kx0 = min(cfg.get("kx_max", 1.35), largura / larg_nat)
    A = [np.asarray(x) > 128 for x in alfas]; meia = [a_[::2, ::2] for a_ in A]
    melhor = None
    for kx in (kx0, kx0 * .96, kx0 * .92, kx0 * .88):
        if larg_nat * kx < cfg.get("preenche_min", 0.80) * largura: continue          # so vale se realmente preenche
        for ky in (1.0, 1.25, 1.5, 1.8, 2.1):
            if ky / kx > PAL.MAX_ALONGA or tam * ky > 520: continue
            ls = PAL._letras(txt, fonte, tam, kx, ky); lm = [(m[::2, ::2], x0 // 2, y0 // 2) for m, x0, y0 in ls]
            x0w, x1w = min(x0 for m, x0, y0 in ls), max(x0 + m.shape[1] for m, x0, y0 in ls)
            if x0w < BOX[0] or x1w > BOX[2]: continue
            for cy in cys:
                if any(cy + y0 < 300 or cy + y0 + m.shape[0] > H for m, _, y0 in ls): continue
                r = []
                for a_ in meia:
                    r.append(PAL.medir(lm, cy // 2, a_))
                    if not .30 <= r[-1][0] <= .55: break
                if not .30 <= r[-1][0] <= .55: continue
                fr = sum(c for c, _ in r) / len(r); pior = min(p_ for _, p_ in r)
                nota = min(pior, .50) + 0.5 * (x1w - x0w) / largura - .04 * (ky / kx - 1) - .3 * abs(fr - .33)     # legivel, larga, pouco deformada
                if melhor is None or nota > melhor[0]: melhor = (nota, kx, ky, cy)
    if melhor is None: return None
    kx, ky, cy = melhor[1:]
    ls = PAL._letras(txt, fonte, tam, kx, ky); r = [PAL.medir(ls, cy, a_) for a_ in A]
    return {"tam": tam, "kx": kx, "ky": ky, "cy": cy, "fracao": round(sum(c for c, _ in r) / len(r), 3), "pior_letra": round(min(p_ for _, p_ in r), 3)}

fonte = a.fonte
plano, descartados = [], []
for d in dest:
    ts = [d["de"] + (d["ate"] - d["de"]) * k for k in (.2, .5, .8)]
    al = [alfa_em(t) for t in ts]
    if any(x is None for x in al): descartados.append({**d, "motivo": "sem quadro de matte"}); continue
    ok_fit, last_try = None, None
    for s_r in cfg["recuos"]:        # 1.0 = sem recuo; menores = pessoa recua (zoom out) para abrir espaco acima da cabeca
        if s_r < 1:
            Mr = np.array([[s_r, 0, W / 2 * (1 - s_r)], [0, s_r, H * (1 - s_r)]], dtype=np.float32)
            imgs = [Image.fromarray(cv2.warpAffine(x, Mr, (W, H), flags=cv2.INTER_LINEAR)) for x in al]
        else:
            imgs = [Image.fromarray(x) for x in al]
        for larg in (BOX[2] - BOX[0], 700, 620, 540):   # largura cheia primeiro; desce em degraus so quando a palavra nao encaixa (piso 540 px, ~70%)
            fit = encaixar_largo(d["texto"], fonte, imgs, larg, range(BOX[1] + 40, 900, 8)) or PAL.encaixar(d["texto"], fonte, imgs, largura=larg, tam_max=cfg["tam_max"], cys=range(BOX[1] + 40, 900, 8))
            ls = PAL._letras(d["texto"], fonte, fit["tam"], fit["kx"], fit["ky"])
            bx = (min(x0 for m, x0, y0 in ls), fit["cy"] + min(y0 for m, x0, y0 in ls), max(x0 + m.shape[1] for m, x0, y0 in ls), fit["cy"] + max(y0 + m.shape[0] for m, x0, y0 in ls))
            dentro = bx[0] >= BOX[0] and bx[2] <= BOX[2] and bx[1] >= BOX[1] and bx[3] <= BOX[3]
            legivel = .30 <= fit["fracao"] <= .55 and fit["pior_letra"] >= .30
            if dentro and legivel: ok_fit = (fit, bx, s_r); break
            last_try = (fit, bx, dentro, legivel)
        if ok_fit: break
    if ok_fit is None:
        fit, bx, dentro, legivel = last_try
        descartados.append({**d, "motivo": f"reprovada mesmo com recuo: fracao {fit['fracao']}, pior letra {fit['pior_letra']}, safe zone {'ok' if dentro else 'fora'}"}); continue
    fit, bx, s_r = ok_fit
    head = np.where(alfa_em((d["de"] + d["ate"]) / 2) > 128)
    y_top = int(head[0].min()) if len(head[0]) else 400
    sel = (head[0] < y_top + 300)
    hx = int(head[1][sel].mean()) if sel.any() else W // 2
    plano.append({**d, "fit": fit, "bbox": [int(v) for v in bx], "origem_zoom": [hx, y_top + 250], "recuo": s_r})

if a.so_medir:
    json.dump({"destaques": [{k: v for k, v in p.items() if k != "_m"} for p in plano], "descartados": descartados}, open(a.log, "w"), ensure_ascii=False, indent=1)
    print(f"so-medir: {len(plano)} encaixam, {len(descartados)} descartadas"); sys.exit(0)

# ---------------------------------------------------------------- camada da palavra (geometria identica a PAL._letras)
def camada(p):
    f = ImageFont.truetype(fonte, p["fit"]["tam"]); tam = p["fit"]["tam"]; kx, ky, cy = p["fit"]["kx"], p["fit"]["ky"], p["fit"]["cy"]
    meio = f.getlength(p["texto"]) / 2
    tela = Image.new("L", (W, tam * 3), 0)
    ImageDraw.Draw(tela).text((W / 2 - meio, tam * 3 // 2), p["texto"], font=f, fill=255, anchor="lm")
    tw, th = round(W * kx), round(tam * 3 * ky)
    tela = tela.resize((tw, th), Image.LANCZOS)
    out = Image.new("L", (W, H), 0)
    out.paste(tela, (round(W / 2 - tw / 2), round(cy - th / 2)))
    return np.asarray(out).astype(np.float32) / 255.0


for p in plano: p["_m"] = camada(p)

# ---------------------------------------------------------------- animacao
def ease_out(x): x = min(max(x, 0), 1); return 1 - (1 - x) ** 3
def ease_io(x): x = min(max(x, 0), 1); return x * x * (3 - 2 * x)

Z = cfg["zoom"]
def zoom_de(t, p, k):
    de, ate = p["de"], p["ate"]
    if t < de - .05 or t > ate: return 1.0
    if k % 2 == 0:   # PUNCH: entra rapido (zoom in), segura, volta suave (zoom out)
        up = ease_out((t - (de - .05)) / .22); dn = ease_io((t - (ate - .45)) / .45)
        return 1 + (Z - 1) * up * (1 - dn)
    # PUSH: aproximacao lenta durante a fala e zoom out rapido no fim
    up = ease_io((t - de) / max(.1, ate - de - .35)); dn = ease_out((t - (ate - .35)) / .35)
    return 1 + (cfg["zoom_push"] - 1) * up * (1 - dn)

def recuo_de(t, p):
    # zoom OUT rapido (pessoa recua) -> segura -> zoom IN de volta ao enquadramento cheio
    if p["recuo"] >= 1: return 1.0
    out = ease_out((t - (p["de"] - .12)) / .32); back = ease_io((t - (p["ate"] - .40)) / .40)
    return 1 - (1 - p["recuo"]) * out * (1 - back)

def opac(t, p):
    return ease_out((t - p["de"]) / .22) * (1 - ease_io((t - (p["ate"] - .2)) / .2))

# ---------------------------------------------------------------- render
wr = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-", "-i", a.v,
                       "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-crf", "17", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-c:a", "copy", a.out], stdin=subprocess.PIPE)
cap.set(cv2.CAP_PROP_POS_FRAMES, 0); alp.set(cv2.CAP_PROP_POS_FRAMES, 0)
cor = np.array(COR[::-1], dtype=np.float32)   # BGR
for i in range(N):
    ok, f = cap.read(); oa, g = alp.read()
    if not ok: break
    t = i / fps
    act = [(k, p) for k, p in enumerate(plano) if p["de"] - .05 <= t <= p["ate"]]
    if act and oa:
        k, p = act[0]
        al = (cv2.resize((g[:, :, 0] if g.ndim == 3 else g), (W, H), interpolation=cv2.INTER_CUBIC).astype(np.float32) / 255.0)
        al = cv2.GaussianBlur(al, (0, 0), 1.0)[:, :, None]
        al_full = al.copy()
        op = opac(t, p); s_in = 0.92 + 0.08 * ease_out((t - p["de"]) / .25)
        m = p["_m"]
        if s_in < 1:   # entrada com leve escala em torno do centro da palavra
            M = cv2.getRotationMatrix2D((W / 2, p["fit"]["cy"]), 0, s_in); m = cv2.warpAffine(m, M, (W, H), flags=cv2.INTER_LINEAR)
        mw = (m * op * cfg["opacidade"])[:, :, None]
        base = f.astype(np.float32)
        sp = recuo_de(t, p)
        if sp < 0.999:        # pessoa recuada: fundo desfocado e escurecido, palavra, pessoa menor por cima (ancorada na base)
            kk = (1 - sp) / (1 - p["recuo"])
            # placa SEM a pessoa: convolucao normalizada ignora os pixels do recorte (senao sobra uma cabeca fantasma desfocada)
            sm = cv2.resize(f, (135, 240), interpolation=cv2.INTER_AREA).astype(np.float32)
            am = cv2.resize(al_full[:, :, 0], (135, 240), interpolation=cv2.INTER_AREA)
            keep = 1.0 - cv2.dilate((am > 0.04).astype(np.uint8), np.ones((9, 9), np.uint8)).astype(np.float32)
            num = cv2.GaussianBlur(sm * keep[:, :, None], (0, 0), 9); den = cv2.GaussianBlur(keep, (0, 0), 9)[:, :, None]
            bgsm = np.where(den > 0.02, num / np.maximum(den, 1e-3), cv2.GaussianBlur(sm, (0, 0), 9))
            bgsm = np.where(keep[:, :, None] > 0.5, cv2.GaussianBlur(sm, (0, 0), 3) * 0 + sm, bgsm)
            bgsm = cv2.GaussianBlur(bgsm, (0, 0), 3)
            plate = cv2.resize(bgsm, (W, H), interpolation=cv2.INTER_CUBIC) * 0.55
            fill = cv2.resize(bgsm, (W, H), interpolation=cv2.INTER_CUBIC)
            hole = cv2.GaussianBlur(cv2.dilate((al_full[:, :, 0] > 0.04).astype(np.uint8), np.ones((25, 25), np.uint8)).astype(np.float32), (0, 0), 6)[:, :, None]
            clean = base * (1 - hole) + fill * hole   # fundo sem a pessoa (evita cabeca fantasma na transicao)
            bgf = clean * (1 - kk) + plate * kk
            Mp = np.array([[sp, 0, W / 2 * (1 - sp)], [0, sp, H * (1 - sp)]], dtype=np.float32)
            per = cv2.warpAffine(base, Mp, (W, H), flags=cv2.INTER_AREA, borderValue=0)
            al = cv2.warpAffine(al[:, :, 0], Mp, (W, H), flags=cv2.INTER_LINEAR)[:, :, None]
            comp = bgf * (1 - mw) + cor * mw
            comp = comp * (1 - al) + per * al
        else:
            comp = base * (1 - mw) + cor * mw
            comp = comp * (1 - al) + base * al            # a pessoa volta por cima da palavra
        s = zoom_de(t, p, k) if p["recuo"] >= 1 else 1.0
        if s > 1.0005:
            ox, oy = p["origem_zoom"]
            M = np.array([[s, 0, ox - s * ox], [0, s, oy - s * oy]], dtype=np.float32)
            comp = cv2.warpAffine(comp, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        f = np.clip(comp, 0, 255).astype(np.uint8)
    wr.stdin.write(f.tobytes())
wr.stdin.close(); wr.wait()

info = {"cinelabs_palavra_sha256": hashlib.sha256(open(f"{CINELABS}/vtool/palavra.py", "rb").read()).hexdigest()[:16],
        "cinelabs_paleta_sha256": hashlib.sha256(open(f"{CINELABS}/vtool/paleta.py", "rb").read()).hexdigest()[:16],
        "paleta": pal["id"] if "id" in pal else a.paleta, "fonte": fonte,
        "destaques": [{k: v for k, v in p.items() if k != "_m"} for p in plano], "descartados": descartados}
if a.log: json.dump(info, open(a.log, "w"), ensure_ascii=False, indent=1)
print(f"enfase: {len(plano)} palavras atras do narrador, {len(descartados)} descartadas; zoom {Z}x/{cfg['zoom_push']}x; paleta {info['paleta']}")
for p in plano: print(f"  {p['texto']} {p['de']}-{p['ate']}s recuo {p['recuo']} cobertura {p['fit']['fracao']} pior letra {p['fit']['pior_letra']} bbox {p['bbox']}")
for d in descartados: print(f"  DESCARTADA {d['texto']}: {d['motivo']}")
