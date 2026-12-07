"""Palavra de destaque ATRÁS da pessoa, com leitura garantida (regra de 04/12: a cabeça escondia letras inteiras mesmo com a cobertura total dentro de 30 a 55%).
A palavra é estreitada e alongada (CSS: transform scale(kx, ky) em volta de (540, cy)) até que CADA letra fique visível; a medida é por letra."""
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
MIN_LETRA = .30                      # fração mínima visível da pior letra
MAX_ALONGA = 2.4                     # ky / kx

def _letras(txt, fonte, tam, kx, ky):
    """máscaras das letras já escaladas, num quadro centrado no ponto (540, cy) da composição: [(array, x0, y0 relativo a cy)]"""
    f = ImageFont.truetype(fonte, tam); meio = f.getlength(txt) / 2; out = []
    for i, c in enumerate(txt):
        tela = Image.new("L", (W, tam * 3), 0)
        ImageDraw.Draw(tela).text((540 - meio + f.getlength(txt[:i]), tam * 3 // 2), c, font=f, fill=255, anchor="lm")     # 'm' = mesmo centro que a linha do CSS
        caixa = tela.getbbox()
        if not caixa: continue
        x0, y0, x1, y1 = caixa; g = tela.crop(caixa)
        X0, X1 = round(540 + (x0 - 540) * kx), round(540 + (x1 - 540) * kx)
        Y0, Y1 = round((y0 - tam * 3 // 2) * ky), round((y1 - tam * 3 // 2) * ky)
        out.append((np.asarray(g.resize((max(1, X1 - X0), max(1, Y1 - Y0)))) > 128, X0, Y0))
    return out

def medir(letras, cy, alfa):
    """(fração coberta da palavra, fração visível da PIOR letra) contra o alfa booleano da camada da frente"""
    tot = cob = 0; pior = 1.0
    for m, x0, y0 in letras:
        y = cy + y0; t = int(m.sum())
        if not t: continue
        c = int((m & alfa[y:y + m.shape[0], x0:x0 + m.shape[1]]).sum())
        tot += t; cob += c; pior = min(pior, 1 - c / t)
    return (cob / tot if tot else 0.0), pior

def encaixar(txt, fonte, alfas, largura=940, tam_max=390, cys=range(560, 1100, 8)):
    """escolhe (kx, ky, cy). alfas: lista de imagens PIL 'L' da camada da frente em instantes da palavra.
    Devolve {tam, kx, ky, cy, fracao, pior_letra}; a cobertura fica em 30 a 55% em TODOS os instantes."""
    tam = min(tam_max, int(200 * largura / ImageFont.truetype(fonte, 200).getlength(txt)))
    A = [np.asarray(a) > 128 for a in alfas]; meia = [a[::2, ::2] for a in A]; melhor = None       # busca em meia resolução; a medida final é na cheia
    for kx in (1.0, .9, .8, .74, .68):
        for ky in (1.0, 1.25, 1.5, 1.8, 2.1):
            if ky / kx > MAX_ALONGA or tam * ky > 520: continue          # teto de altura: a palavra não toma a tela
            ls = _letras(txt, fonte, tam, kx, ky); lm = [(m[::2, ::2], x0 // 2, y0 // 2) for m, x0, y0 in ls]
            for cy in cys:
                if any(cy + y0 < 300 or cy + y0 + m.shape[0] > H for m, _, y0 in ls): continue
                r = []
                for a in meia:
                    r.append(medir(lm, cy // 2, a))
                    if not .30 <= r[-1][0] <= .55: break
                if not .30 <= r[-1][0] <= .55: continue
                fr = sum(c for c, _ in r) / len(r); pior = min(p for _, p in r)
                nota = min(pior, .50) - .04 * (ky / kx - 1) - .3 * abs(fr - .33)     # legível, sem deformar à toa
                if melhor is None or nota > melhor[0]: melhor = (nota, kx, ky, cy)
    kx, ky, cy = melhor[1:] if melhor else (1.0, 1.0, 900)              # sem posição válida: a medida real vai para o portão reprovar com o nome
    ls = _letras(txt, fonte, tam, kx, ky); r = [medir(ls, cy, a) for a in A]
    return {"tam": tam, "kx": kx, "ky": ky, "cy": cy, "fracao": round(sum(c for c, _ in r) / len(r), 3), "pior_letra": round(min(p for _, p in r), 3)}
