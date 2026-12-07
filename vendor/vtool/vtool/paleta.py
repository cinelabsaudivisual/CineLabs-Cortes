"""Sistema ÚNICO de paletas para todos os estilos e sub-estilos: presets curados por ofício + cores do usuário + CRIVO ESTÉTICO automático.
Nada engessado: resolver(cores) aceita um id de preset, hex do usuário (1 a 3 acentos, fundo opcional, modo claro/escuro) ou preset com ajustes.
Crivo (princípios de TASTE e glassmorphism-motion): contraste do texto no PIOR ponto do fundo (≥ 4,5:1; secundário ≥ 3:1), sem preto/branco puros, fundo quieto, acentos vivos
mas sem neon (croma), cores distintas entre si (matiz e visão deuteranópica), gradientes interpolados em OKLCH (sem meio-termo cinza), sombra tingida de baixa opacidade,
violeta/lavanda só por escolha explícita (aviso, não bloqueio). Toda paleta sai daqui já verificada, com as medidas e as correções feitas."""
import colorsys, math

# ---------------------------------------------------------------- cor: sRGB <-> OKLab/OKLCH
def hex2rgb(h): h = h.lstrip("#"); return [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
def rgb2hex(c): return "#%02X%02X%02X" % tuple(max(0, min(255, round(x * 255))) for x in c)
def _lin(c): return c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4
def _gam(c): return 12.92 * c if c <= .0031308 else 1.055 * c ** (1 / 2.4) - .055
def hex2lab(h):
    r, g, b = [_lin(x) for x in hex2rgb(h)]
    l = .4122214708 * r + .5363325363 * g + .0514459929 * b; m = .2119034982 * r + .6806995451 * g + .1073969566 * b; s = .0883024619 * r + .2817188376 * g + .6299787005 * b
    l, m, s = l ** (1 / 3), m ** (1 / 3), s ** (1 / 3)
    return [.2104542553 * l + .793617785 * m - .0040720468 * s, 1.9779984951 * l - 2.428592205 * m + .4505937099 * s, .0259040371 * l + .7827717662 * m - .808675766 * s]
def lab2hex(L, a, b):
    l = (L + .3963377774 * a + .2158037573 * b) ** 3; m = (L - .1055613458 * a - .0638541728 * b) ** 3; s = (L - .0894841775 * a - 1.291485548 * b) ** 3
    r = 4.0767416621 * l - 3.3077115913 * m + .2309699292 * s; g = -1.2684380046 * l + 2.6097574011 * m - .3413193965 * s; bb = -.0041960863 * l - .7034186147 * m + 1.707614701 * s
    return rgb2hex([_gam(max(0, min(1, x))) for x in (r, g, bb)])
def lch(h): L, a, b = hex2lab(h); return L, math.hypot(a, b), math.degrees(math.atan2(b, a)) % 360
def from_lch(L, C, H):
    # reduz o croma até caber no gamut sRGB (sem recorte que mude o matiz)
    for _ in range(40):
        a, b = C * math.cos(math.radians(H)), C * math.sin(math.radians(H)); l = (L + .3963377774 * a + .2158037573 * b) ** 3; m = (L - .1055613458 * a - .0638541728 * b) ** 3; s = (L - .0894841775 * a - 1.291485548 * b) ** 3
        r, g, bb = 4.0767416621 * l - 3.3077115913 * m + .2309699292 * s, -1.2684380046 * l + 2.6097574011 * m - .3413193965 * s, -.0041960863 * l - .7034186147 * m + 1.707614701 * s
        if all(-.002 <= x <= 1.002 for x in (r, g, bb)): break
        C *= .94
    return lab2hex(L, C * math.cos(math.radians(H)), C * math.sin(math.radians(H)))
def lum(h):
    r, g, b = [_lin(x) for x in hex2rgb(h)]; return .2126 * r + .7152 * g + .0722 * b
def contraste(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True); return (la + .05) / (lb + .05)
def misturar(a, b, t):
    A, B = hex2lab(a), hex2lab(b); return lab2hex(*[A[i] + (B[i] - A[i]) * t for i in range(3)])
def sobre(fg, alfa, bg): return rgb2hex([hex2rgb(fg)[i] * alfa + hex2rgb(bg)[i] * (1 - alfa) for i in range(3)])
def dh(a, b): d = abs(a - b) % 360; return min(d, 360 - d)
def de_ok(a, b): A, B = hex2lab(a), hex2lab(b); return math.dist(A, B)
def deuteranopia(h):                                     # Machado 2009 (severidade 1,0), em sRGB linear
    r, g, b = [_lin(x) for x in hex2rgb(h)]
    return rgb2hex([_gam(max(0, min(1, v))) for v in (.367322 * r + .860646 * g - .227968 * b, .280085 * r + .672501 * g + .047413 * b, -.01182 * r + .04294 * g + .968881 * b)])

def gradiente(a, b, n=5):
    """interpola em OKLCH (matiz pelo caminho curto): o meio-termo mantém o croma, sem o cinza de uma mistura em sRGB"""
    La, Ca, Ha = lch(a); Lb, Cb, Hb = lch(b); dH = ((Hb - Ha + 180) % 360) - 180
    return [from_lch(La + (Lb - La) * i / (n - 1), Ca + (Cb - Ca) * i / (n - 1), Ha + dH * i / (n - 1)) for i in range(n)]

# ---------------------------------------------------------------- presets curados (ofício = ofícios para os quais foram feitos; nunca escolhidos por gosto do momento)
def _p(id, nome, modo, tags, oficios, fundo, fundo2, tinta, acentos, **kw): return dict(id=id, nome=nome, modo=modo, tags=tags, oficios=oficios, fundo=fundo, fundo2=fundo2, tinta=tinta, acentos=acentos, **kw)
PRESETS = [p for p in [
    _p("noite-ciano", "Noite e ciano", "escuro", ["frio"], ["saas", "devtool", "ai", "fintech"], "#060B1E", "#0B1B3A", "#E8EEFF", ["#3BC9FF", "#2F7BFF", "#FF7A59"]),
    _p("grafite-ambar", "Grafite e âmbar", "escuro", ["quente-frio"], ["hardware", "fintech", "workshop", "agency"], "#0C0D10", "#17181D", "#F1EEE8", ["#FFB020", "#2DD4BF", "#FF5D73"]),
    _p("esmeralda-ouro", "Esmeralda e ouro", "escuro", ["natural"], ["wellness", "fintech", "clinic", "hotel"], "#04120F", "#0A2A22", "#EAF5EE", ["#34D399", "#E8C468", "#4FB3FF"]),
    _p("vinho-champanhe", "Vinho e champanhe", "escuro", ["luxo"], ["beauty", "restaurant", "wedding", "hotel"], "#14070D", "#2A0F1B", "#F8ECEF", ["#E6A6B8", "#D9B26F", "#B8416F"]),
    _p("petroleo-coral", "Petróleo e coral", "escuro", ["quente-frio"], ["studio", "agency", "consumer-product", "cafe"], "#041619", "#0A2F36", "#E9F6F5", ["#FF6B57", "#2EC4B6", "#F5C26B"]),
    _p("azul-real-ouro", "Azul-real e ouro", "escuro", ["corporativo"], ["law", "fintech", "agency", "clinic"], "#050B26", "#0E1C52", "#EDF1FF", ["#F2C14E", "#4C7DFF", "#A8C0FF"]),
    _p("carvao-lima", "Carvão e lima", "escuro", ["energia"], ["game", "devtool", "hardware", "ai"], "#08090B", "#13161B", "#EEF1E6", ["#C6F432", "#36D1DC", "#FF5E8A"]),
    _p("terra-cobre", "Terra e cobre", "escuro", ["artesanal"], ["cafe", "bakery", "workshop", "restaurant"], "#130C08", "#2A1A10", "#F6ECDF", ["#F27A2E", "#5FD39A", "#F2D8A7"]),
    _p("aurora-violeta", "Aurora violeta", "escuro", ["violeta"], ["ai", "game", "studio"], "#070A24", "#121642", "#EEF2FF", ["#7B5CFF", "#FF6FD8", "#3BC9FF"]),
    _p("gelo-menta", "Gelo e menta", "claro", ["frio"], ["clinic", "wellness", "saas", "fintech"], "#EEF4F7", "#DCE8EE", "#14222B", ["#0E8F94", "#3A7BD5", "#E0782F"]),
    _p("areia-sage", "Areia e sage", "claro", ["natural"], ["cafe", "bakery", "wellness", "retail"], "#F3EFE7", "#E5DFD2", "#1F2A22", ["#12975F", "#D9731A", "#2F6FD0"]),
    _p("porcelana-cobalto", "Porcelana e cobalto", "claro", ["corporativo"], ["law", "agency", "saas", "hotel"], "#F5F6F8", "#E6E9EF", "#161B2E", ["#1F4FD8", "#E4572E", "#17A398"]),
    _p("vox-editorial", "VOX editorial (papel, vermelho e marinho)", "claro", ["natural"], ["studio", "agency", "law", "clinic"], "#EEE5D3", "#E2D5BC", "#221E1C", ["#B02A2E", "#34466B", "#8A6A3D"]),
    _p("colagem-festa", "Colagem festa", "escuro", ["violeta", "energia"], ["studio", "agency", "consumer-product"], "#170C2E", "#2A1650", "#F6EFE2", ["#FF4F8B", "#FFD23F", "#FF7A29"]),
    _p("colagem-papel", "Colagem papel", "claro", ["violeta", "energia"], ["studio", "agency", "retail"], "#F6EFE2", "#E9DFCB", "#1B1226", ["#D6246E", "#5B2BD6", "#D9660F"]),
] if p]
DEFAULT = {"ui": "noite-ciano", "holograma": "noite-ciano", "narrado": "noite-ciano"}

# ---------------------------------------------------------------- crivo estético
def _pior_fundo(p):
    """pior ponto atrás do texto: o fundo secundário já tomado pelo acento mais claro, e só então o vidro por cima"""
    claro = max(p["acentos"], key=lambda h: lum(h)); base = misturar(p["fundo2"], claro, .38 if p["modo"] == "escuro" else .22)
    vidro = sobre(misturar(p["fundo"], "#000000", .35) if p["modo"] == "escuro" else misturar(p["fundo"], "#FFFFFF", .5), .24 if p["modo"] == "escuro" else .30, base); return vidro, base

def crivo(p, corrigir=True):
    """-> (paleta possivelmente corrigida, relatório {ok, erros, avisos, correcoes, medidas}); `corrigir` ajusta o que dá (croma, luminosidade, tinta)"""
    p = {**p, "acentos": list(p["acentos"])}; rel = {"erros": [], "avisos": [], "correcoes": [], "medidas": {}}; esc = p["modo"] == "escuro"
    # 1) fundo quieto e na faixa certa
    for k in ("fundo", "fundo2"):
        L, C, H = lch(p[k]); alvoL = (.05, .20) if esc else (.88, .985); nL = min(max(L, alvoL[0]), alvoL[1]); nC = min(C, .07)
        if abs(nL - L) > .003 or nC < C - .001:
            if corrigir: p[k] = from_lch(nL, nC, H); rel["correcoes"].append(f"{k}: luminosidade/croma ajustados para fundo quieto")
            else: rel["avisos"].append(f"{k} fora da faixa de fundo quieto")
    # 2) tinta sem preto/branco puros
    L, C, H = lch(p["tinta"]); alvoL = (.88, .97) if esc else (.10, .30)
    if not (alvoL[0] <= L <= alvoL[1]) or C > .05:
        if corrigir: p["tinta"] = from_lch(min(max(L, alvoL[0]), alvoL[1]), min(C, .04), H); rel["correcoes"].append("tinta: sem branco/preto puro e sem croma forte")
    # 3) acentos: croma na faixa (vivo, sem neon) e legíveis sobre o fundo
    for i, a in enumerate(p["acentos"]):
        L, C, H = lch(a); nC = min(max(C, .12 if esc else .10), .27); nL = min(max(L, .55), .90) if esc else min(max(L, .38), .62)
        if abs(nC - C) > .004 or abs(nL - L) > .004:
            if corrigir: p["acentos"][i] = from_lch(nL, nC, H); rel["correcoes"].append(f"acento {i + 1}: croma/luminosidade na faixa vivo-sem-neon")
            else: rel["avisos"].append(f"acento {i + 1} fora da faixa de croma")
    # 4) contraste do texto no PIOR ponto
    vidro, base = _pior_fundo(p); c1 = contraste(p["tinta"], vidro)
    if c1 < 4.5 and corrigir:
        for _ in range(30):
            L, C, H = lch(p["tinta"]); p["tinta"] = from_lch(min(.97, L + .015) if esc else max(.08, L - .015), C, H); vidro, base = _pior_fundo(p)
            if contraste(p["tinta"], vidro) >= 4.5: break
        rel["correcoes"].append("tinta: ajustada para contraste ≥ 4,5:1 no pior ponto"); c1 = contraste(p["tinta"], vidro)
    p["mudo"] = misturar(p["tinta"], vidro, .38); c2 = contraste(p["mudo"], vidro)
    if c2 < 3.0 and corrigir: p["mudo"] = misturar(p["tinta"], vidro, .22); c2 = contraste(p["mudo"], vidro)
    if c1 < 4.5: rel["erros"].append(f"contraste da tinta {c1:.1f}:1 < 4,5:1")
    if c2 < 3.0: rel["erros"].append(f"contraste do texto secundário {c2:.1f}:1 < 3:1")
    # 4b) cena viva: cada acento se destaca do fundo (≥3:1) e ao menos um é saturado e claro (evita imagem desbotada)
    for i, a in enumerate(p["acentos"]):
        cc = contraste(a, p["fundo"]); rel["medidas"][f"contraste_acento{i + 1}_fundo"] = round(cc, 2)
        if cc < 3.0: rel["avisos"].append(f"acento {i + 1} com pouco contraste sobre o fundo ({cc:.1f}:1 < 3:1)")
    if not any(lch(a)[1] >= .15 for a in p["acentos"]): rel["avisos"].append("nenhum acento com croma ≥ .15: cena tende a ficar desbotada")
    # 5) acentos distintos entre si (matiz) e para daltônicos
    hs = [lch(a)[2] for a in p["acentos"]]; Ls = [lch(a)[0] for a in p["acentos"]]
    for i in range(len(hs)):
        for j in range(i + 1, len(hs)):
            if dh(hs[i], hs[j]) < 28 and abs(Ls[i] - Ls[j]) < .10: rel["avisos"].append(f"acentos {i + 1} e {j + 1} muito parecidos (matiz e luminosidade)")
    d12 = de_ok(deuteranopia(p["acentos"][0]), deuteranopia(p["acentos"][1])); rel["medidas"]["deuteranopia_a1_a2"] = round(d12, 3)
    if d12 < .07: rel["avisos"].append("acento 1 e 2 se confundem para quem tem deuteranopia")
    # 6) gradientes: sem meio-termo morto (croma colapsado) e sem salto grande de luminosidade
    for i, j in ((0, 1), (1, 2), (0, 2)):
        a, b = p["acentos"][i], p["acentos"][j]; mid = gradiente(a, b, 3)[1]; ca, cb, cm = lch(a)[1], lch(b)[1], lch(mid)[1]
        if cm < .55 * min(ca, cb): rel["avisos"].append(f"gradiente {i + 1}→{j + 1}: meio-termo apagado")
        if abs(lch(a)[0] - lch(b)[0]) > .38: rel["avisos"].append(f"gradiente {i + 1}→{j + 1}: salto de luminosidade alto")
    # 7) violeta/lavanda só por escolha explícita
    viol = [i + 1 for i, a in enumerate(p["acentos"]) if lch(a)[1] > .10 and 285 <= lch(a)[2] <= 335]
    if viol and "violeta" not in p.get("tags", []): rel["avisos"].append(f"acento(s) {viol} em violeta/lavanda: aparência genérica de IA; mantido só se for escolha sua")
    # 8) sombra tingida de baixa opacidade (nunca preto duro)
    L, C, H = lch(p["fundo"]); p["sombra"] = from_lch(max(.02, L * .45) if esc else max(.15, L * .35), min(C * 1.3, .09), H); p["sombra_alfa"] = .30 if esc else .16
    p["luz"] = misturar(p["tinta"], max(p["acentos"], key=lambda h: lum(h)), .22)
    p["orbes"] = [p["acentos"][0], p["acentos"][1], p["acentos"][2], misturar(p["acentos"][0], p["fundo2"], .45), misturar(p["acentos"][1], p["fundo2"], .45)]
    p["gradientes"] = {"a": gradiente(p["acentos"][0], p["acentos"][1], 6), "b": gradiente(p["acentos"][1], p["acentos"][2], 6), "c": gradiente(p["acentos"][2], p["acentos"][0], 6)}
    hs.sort(); gaps = [(hs[(i + 1) % len(hs)] - hs[i]) % 360 for i in range(len(hs))]
    p["harmonia"] = "monocromática" if max(hs) - min(hs) < 30 else "análoga" if max(gaps) > 220 else "triádica" if min(gaps) > 85 else "complementar" if any(150 <= dh(a, b) <= 210 for a in hs for b in hs) else "mista"
    rel["medidas"].update(contraste_tinta=round(c1, 2), contraste_mudo=round(c2, 2), harmonia=p["harmonia"], modo=p["modo"])
    rel["ok"] = not rel["erros"]; return p, rel

# ---------------------------------------------------------------- do usuário
def de_usuario(acentos, fundo=None, modo="escuro", nome="personalizada", tinta=None):
    """de 1 a 3 hex do usuário (e fundo opcional) a uma paleta completa: o que falta é derivado do matiz (fundo quieto tingido, 2º/3º acentos em harmonia)"""
    acentos = [a.upper() for a in acentos]; esc = modo == "escuro"; L0, C0, H0 = lch(acentos[0])
    if len(acentos) < 2: acentos.append(from_lch(L0, max(C0 * .9, .12), (H0 + 38) % 360))
    if len(acentos) < 3:                                  # o 3º acento vai para o matiz mais distante dos que já existem
        usados = [lch(a)[2] for a in acentos]; H3 = max(((H0 + d) % 360 for d in (60, 120, 180, 240, 300)), key=lambda h: min(dh(h, u) for u in usados))
        acentos.append(from_lch(min(.88, L0 + .05), max(C0 * .85, .12), H3))
    f = fundo.upper() if fundo else from_lch(.15 if esc else .95, .035, H0)
    f2 = from_lch(.21 if esc else .90, .05, lch(f)[2]) if fundo is None else misturar(f, acentos[0], .12)
    t = tinta or from_lch(.94 if esc else .20, .015, lch(f)[2])
    return crivo(_p("usuario", nome, modo, ["usuario"], [], f, f2, t, acentos[:3]))

def listar(oficio=None, modo=None):
    out = [p for p in PRESETS if (not oficio or oficio in p["oficios"]) and (not modo or p["modo"] == modo)]
    return out

def resolver(cores=None, estilo="ui"):
    """cores: None -> preset padrão do estilo | id de preset | {"preset": id, "acentos": [...], "fundo": hex, "modo": ...} | {"acentos": [hex...], "fundo"?: hex, "modo"?: ...}.
    -> (paleta, relatório)"""
    if cores is None: cores = DEFAULT.get(estilo, "noite-ciano")
    if isinstance(cores, str):
        p = next((x for x in PRESETS if x["id"] == cores), None)
        if not p: raise ValueError(f"paleta '{cores}' desconhecida: {', '.join(x['id'] for x in PRESETS)}")
        return crivo(p)
    base = next((x for x in PRESETS if x["id"] == cores.get("preset")), None) if cores.get("preset") else None
    if base:
        p = {**base, **{k: v for k, v in cores.items() if k in ("fundo", "fundo2", "tinta", "modo")}}
        if cores.get("acentos"): p["acentos"] = [a.upper() for a in cores["acentos"]] + base["acentos"][len(cores["acentos"]):]
        return crivo(p)
    if not cores.get("acentos"): raise ValueError("informe 'acentos' (1 a 3 hex) ou 'preset'")
    return de_usuario(cores["acentos"], cores.get("fundo"), cores.get("modo", "escuro"), cores.get("nome", "personalizada"), cores.get("tinta"))

# produções aprovadas antes da regra de 04/12: cores fixas no código aprovado; mudar exige nova aprovação
ANTERIORES = ("e12_video", "e14_video", "showreel_video", "showreel3d_video")

# ---------------------------------------------------------------- troca de paleta nos estilos aprovados
# cores originais de cada estilo, por papel (destaque 1, destaque 2): é o matiz delas que vira o matiz da paleta escolhida
ORIGEM = {"E12": ["#FF8A3C"], "E13": ["#FFC24A"], "E14": ["#8FB0FF"], "E15": ["#35E6FF", "#FFC24A"]}
ENV = "CINELABS_CORES"

def escolhida():
    """paleta do projeto em uso (variável de ambiente posta pelo motor por batidas a partir de roteiro.json 'cores'); None = cores originais"""
    import json, os
    v = os.environ.get(ENV)
    return resolver(json.loads(v))[0] if v else None

def _giro(h, pares, folga=45):
    """cor `h` na nova paleta: se o matiz é o de um destaque original, gira para o destaque escolhido mantendo luz e saturação relativas; neutros não mudam"""
    L, C, H = lch(h)
    if C < .04: return h
    de, para = min(pares, key=lambda p: dh(H, lch(p[0])[2]))
    Lo, Co, Ho = lch(de); Ln, Cn, Hn = lch(para)
    if dh(H, Ho) > folga: return h
    return from_lch(min(.98, max(.04, L + (Ln - Lo) * .6)), min(.3, C * Cn / max(Co, .04)), (Hn + ((H - Ho + 180) % 360 - 180)) % 360)

def _pares(estilo, p): return [(o, p["acentos"][i]) for i, o in enumerate(ORIGEM[estilo])]

def recolorir(texto, estilo, p=None):
    """troca as cores literais (#hex e rgb/rgba, inclusive as montadas no JavaScript) da composição; sem paleta escolhida devolve o texto intacto"""
    import re
    p = p or escolhida()
    if not p: return texto
    par = _pares(estilo, p)
    texto = re.sub(r"#([0-9a-fA-F]{6})\b", lambda m: _giro("#" + m[1], par), texto)
    def rgb(m):
        r, g, b = [int(x) for x in m.group(2, 3, 4)]; n = _giro("#%02X%02X%02X" % (r, g, b), par).lstrip("#")
        return f"{m[1]}({int(n[0:2], 16)},{int(n[2:4], 16)},{int(n[4:6], 16)}"
    return re.sub(r"\b(rgba?)\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)", rgb, texto)

def tingir_video(arquivo, estilo, p=None):
    """gira o matiz de uma placa 3D (nunca da camada da pessoa) para o destaque escolhido; sem paleta, não toca no arquivo"""
    import os, subprocess
    p = p or escolhida()
    if not p: return False
    giro = ((lch(p["acentos"][0])[2] - lch(ORIGEM[estilo][0])[2] + 180) % 360) - 180
    # placa neutra com luz azulada (E14): gira só os azuis; girar tudo esverdeava a luz quente do palco
    filtro = f"huesaturation=hue={giro:.1f}:colors=b+c:strength=3" if estilo == "E14" else f"hue=h={giro:.1f}"
    tmp = arquivo + ".cor.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", arquivo, "-vf", f"{filtro},format=yuv420p", "-c:v", "libx264", "-crf", "11", "-preset", "slow", "-g", "10", "-video_track_timescale", "15360", tmp], check=True)
    os.replace(tmp, arquivo); return True

def tingir_video_alfa(arquivo, estilo, p=None):
    """o mesmo giro numa camada webm com transparência (a borda do objeto que passa na frente da palavra)"""
    import os, subprocess
    p = p or escolhida()
    if not p: return False
    giro = ((lch(p["acentos"][0])[2] - lch(ORIGEM[estilo][0])[2] + 180) % 360) - 180
    tmp = arquivo + ".cor.webm"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-c:v", "libvpx-vp9", "-i", arquivo, "-vf", f"split[a][b];[b]alphaextract[al];[a]hue=h={giro:.1f},format=yuv420p[c];[c][al]alphamerge,format=yuva420p",
                    "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", "16", "-auto-alt-ref", "0", "-cpu-used", "4", "-row-mt", "1", "-g", "10", tmp], check=True)
    os.replace(tmp, arquivo); return True

def conferir_projeto(roteiro, pasta):
    """-> erros: todo projeto novo declara as cores em roteiro.json ('cores': id de preset ou hex do usuário) e elas passam no crivo"""
    import os
    cores = roteiro.get("cores")
    if not cores and os.path.basename(os.path.normpath(pasta)) in ANTERIORES: return []          # sem escolha: as cores originais
    if not cores: return ["projeto sem paleta escolhida (roteiro.json: 'cores' = id de preset ou {'acentos': [...]}; veja `cinelabs paletas`)"]
    try: _, rel = resolver(cores)
    except (ValueError, KeyError) as e: return [f"paleta inválida: {e}"]
    return [f"paleta reprovada no crivo: {x}" for x in rel["erros"]]

def para_cue(p):
    """subconjunto que os motores de tempo real leem"""
    return {k: p[k] for k in ("fundo", "fundo2", "tinta", "mudo", "acentos", "orbes", "luz", "sombra", "sombra_alfa", "modo", "gradientes")}

def para_spec(p):
    """tokens que os estilos HTML (narrado, E14) já usam em spec['paleta']"""
    return {"fundo": p["fundo"], "acento_1": p["acentos"][0], "acento_1_claro": misturar(p["acentos"][0], p["tinta"], .35), "acento_2": p["acentos"][1], "destaque_legenda": misturar(p["acentos"][1], p["tinta"], .25)}


def garantir_contraste(pal, minimo=3.0):
    """Sub-estilos de referência (E2…E13): só corrige o que reprova de fato — acento_1/acento_2 com menos de 3:1 sobre o fundo são clareados ou escurecidos em OKLCH (matiz e croma mantidos).
    Preto/branco, monocromia e cromados de propósito não são tocados (identidade da referência)."""
    pal = dict(pal); fundo = pal["fundo"]; esc = lch(fundo)[0] < .5
    for k in ("acento_1", "acento_2"):
        h = pal[k]
        if contraste(h, fundo) >= minimo: continue
        L, C, H = lch(h)
        for _ in range(60):
            L = min(.97, L + .01) if esc else max(.03, L - .01); h2 = from_lch(L, C, H)
            if contraste(h2, fundo) >= minimo:
                pal[k] = h2
                if pal.get("destaque_legenda") == h: pal["destaque_legenda"] = h2
                break
    return pal

def para_diagramas(p):
    """paleta completa -> ({fundo, fundo2, tinta, a1, a2, a3, claro}, relatório): acentos ≥ 3:1 e tinta ≥ 4,5:1 sobre o fundo, sem neon, sem branco/preto puro"""
    fundo = p["fundo"]; esc = p["modo"] == "escuro"; ac = list(p["acentos"]); ac += [ac[-1]] * (3 - len(ac)); rel = {"erros": [], "avisos": [], "correcoes": []}
    c = {"fundo": fundo, "fundo2": p.get("fundo2", fundo), "tinta": p["tinta"], "claro": not esc}
    for k, h, minimo in (("a1", ac[0], 3.0), ("a2", ac[1], 3.0), ("a3", ac[2], 3.0), ("tinta", p["tinta"], 4.5)):
        L, C, H = lch(h)
        if C > .22: h = from_lch(L, .22, H); rel["correcoes"].append(f"{k}: croma reduzido (sem neon)")
        for _ in range(80):
            if contraste(h, fundo) >= minimo: break
            L, C, H = lch(h); h = from_lch(min(.97, L + .01) if esc else max(.03, L - .01), C, H); rel["correcoes"].append(f"{k}: luminosidade ajustada para contraste")
        if contraste(h, fundo) < minimo: rel["erros"].append(f"{k} sem contraste {minimo}:1 sobre o fundo")
        c[k] = h
    if c["tinta"].upper() in ("#FFFFFF", "#000000"): rel["erros"].append("tinta pura (#FFF/#000)")
    rel["ok"] = not rel["erros"]; return c, rel

# ---------------------------------------------------------------- paleta do corpo humano (mundo 3D `anatomia`)
# Cada sistema anatômico tem um PAPEL de cor (convenção de atlas: músculo vermelho, nervo amarelo, vaso rosa/vermelho, órgão laranja, ORL verde-água, osso marfim); matiz parte da convenção e é puxado 6 % para o
# matiz do acento da paleta (coesão), enquanto luminosidade e croma saem da paleta e do fundo. Crivo (TASTE: contraste, croma sem neon, distinção entre papéis; glassmorphism-motion: vidro legível).
SIS_ANAT = {"ossos": None, "odonto": None, "articulacoes": "a1", "musculos": 25, "vasos": 350, "orgaos": 58, "nervos": 100, "ent": 175}
SIS_L = {"musculos": .68, "vasos": .66, "orgaos": .76, "nervos": .88, "ent": .80}      # luminosidade por papel (distingue papéis de matiz próximo: nervo claro, órgão médio, vaso escuro)
def para_anatomia(p):
    """paleta completa (paleta.resolver) -> ({fundo, tinta, a1, a2, sis:{sistema: hex}}, relatório {ok, erros, avisos, correcoes, medidas})"""
    fundo, tinta = p["fundo"], p["tinta"]; esc = p["modo"] == "escuro"; a1, a2 = p["acentos"][0], p["acentos"][1]
    C0 = max(.12, min(.20, sum(lch(a)[1] for a in p["acentos"]) / len(p["acentos"]))); H1 = lch(a1)[2]; rel = {"erros": [], "avisos": [], "correcoes": [], "medidas": {}}; sis = {}
    for k, h in SIS_ANAT.items():
        if h is None: L0, Ct, Ht = lch(tinta); sis[k] = from_lch(min(.93, max(.82, L0)) if esc else .35, min(.05, Ct + .02), Ht if k == "ossos" else Ht)
        elif h == "a1": sis[k] = a1
        else:
            Hd = (h + ((H1 - h + 180) % 360 - 180) * .06) % 360; sis[k] = from_lch(SIS_L[k] if esc else {'musculos': .52, 'vasos': .36}.get(k, SIS_L[k] - .30), C0 * (1.1 if k == 'vasos' else 1.0), Hd)
    for k in sis:                                                              # 1) contraste ≥ 3:1 sobre o fundo (clarear/escurecer em OKLCH)
        for _ in range(60):
            if contraste(sis[k], fundo) >= 3.0: break
            L, C, H = lch(sis[k]); sis[k] = from_lch(min(.97, L + .01) if esc else max(.03, L - .01), C, H); rel["correcoes"].append(f"{k}: luminosidade ajustada para contraste ≥ 3:1")
        rel["medidas"][k] = round(contraste(sis[k], fundo), 2)
    ks = list(sis)                                                             # 2) papéis distinguíveis (distância OKLab ≥ .08) e também para deuteranopia (≥ .05): gira o matiz do papel que reprova
    for i in range(len(ks)):
        for j in range(i):
            a, b = ks[i], ks[j]
            if SIS_ANAT[a] is None or SIS_ANAT[b] is None and False: continue
            for _ in range(24):
                if de_ok(sis[a], sis[b]) >= .08 and de_ok(deuteranopia(sis[a]), deuteranopia(sis[b])) >= .05: break
                if SIS_ANAT[a] in (None, "a1"): break
                if rel['correcoes'].count(f'{a}: matiz girado') >= 2: break
                L, C, H = lch(sis[a]); sis[a] = from_lch(L, C, (H + 7) % 360); rel['correcoes'].append(f'{a}: matiz girado')
    outros = [k for k in sis if k not in ("articulacoes",)]                       # articulações usam o acento: se ele coincide com um papel (acento quente), gira o matiz só delas
    livre = lambda h: all(de_ok(h, sis[k]) >= .08 for k in outros)
    if not livre(sis["articulacoes"]):
        L, C, H = lch(a1)
        for d, dL in [(d, dL) for dL in (0, .12, -.12) for d in (25, -25, 50, -50, 80, -80, 115, -115, 150, 180)]:
            h = from_lch(min(.95, max(.2, L + dL)), min(.2, max(C, .1)), (H + d) % 360)
            if contraste(h, fundo) >= 3.0 and livre(h): sis["articulacoes"] = h; rel["correcoes"].append("articulacoes: matiz próprio para não repetir outro papel"); rel["medidas"]["articulacoes"] = round(contraste(h, fundo), 2); break
    neutros = {"ossos", "odonto"}                                              # marfim e quase branco são parecidos de propósito
    ks = list(sis)
    for i in range(len(ks)):
        for j in range(i):
            if not {ks[i], ks[j]} <= neutros and de_ok(sis[ks[i]], sis[ks[j]]) < .08: rel["avisos"].append(f"{ks[i]} e {ks[j]} ainda parecidos (distância {de_ok(sis[ks[i]], sis[ks[j]]):.2f})")
    for k, h in sis.items():                                                   # 3) croma sem neon e sem preto/branco puro
        C = lch(h)[1]
        if C > .22: L, _, H = lch(h); sis[k] = from_lch(L, .22, H); rel["correcoes"].append(f"{k}: croma reduzido (sem neon)")
    if tinta.upper() in ("#FFFFFF", "#000000"): rel["erros"].append("tinta pura (#FFF/#000)")
    rel["ok"] = not rel["erros"]
    return {"fundo": fundo, "tinta": tinta, "a1": a1, "a2": a2, "sis": sis}, rel
