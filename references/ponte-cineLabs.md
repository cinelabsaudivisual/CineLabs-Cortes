# Ponte de leitura com a CineLabs (vtool)

**A CineLabs-Cortes é outra ferramenta. Não confundir, não duplicar, não editar nada da CineLabs.**
A CineLabs (`/Volumes/NVME/Ferramentas/vtool`, skill `cinelabs`) está em construção e validação. A CineLabs-Cortes só **lê** o que ela já tem validado, em tempo de execução. Nenhum arquivo foi copiado de lá.

## O que é lido (e por quem)
| Regra / recurso | Origem na CineLabs | Quem usa aqui |
|---|---|---|
| Encaixe da palavra de destaque atrás da pessoa: 30 a 55% coberta, **pior letra com 30% ou mais visível**, medida por letra | `vtool/vtool/palavra.py` → `encaixar()`, `_letras()` | `scripts/enfase.py` importa o módulo (sem gravar `__pycache__` lá) |
| Paletas: 15 presets (`esmeralda-ouro`, `vinho-champanhe`…), cores do usuário e crivo estético (contraste ≥ 4,5:1, sem preto/branco puro) | `vtool/vtool/paleta.py` → `resolver()`, `de_usuario()`, `listar()` | `enfase.py` (cor da palavra); a mesma cor vai ao destaque da legenda |
| Recorte da pessoa (RobustVideoMatting, Apple GPU) | `matting/rvm_video.py` (RobustVideoMatting clonado por `scripts/ambiente.py`) | `cortes.py render` (`--alpha`) |
| Legenda: frases de até 4 palavras, quebra em pausa ≥ 0,35 s ou pontuação | `vtool/vtool/prep_raw.py` → `agrupar` | mesma lógica em `lines_of` (≤ 4 palavras, ≤ 20 letras) |
| Texto nunca menor que 34 px no palco de 1080; nada cobre o rosto; zona segura | `docs/ESTILOS.md` (qualidade medida) | regras do `verify` e do `enfase` |
| Volume −14 LUFS (±1), pico até −1,5 dBTP | `docs/ESTILOS.md` | `regras.json > audio` |
| Fonte menor que o quadro: Real-ESRGAN leve a 50% de mistura, nunca o resultado puro; avisar que continua ampliada | `docs/ESTILOS.md`, `vtool/vtool/ampliar.py` | **não aplicado** (custo de tempo não medido aqui); ver SKILL.md |
| Tempo: acima de 20 min de render, avisar quanto vai levar e pedir aprovação antes | `docs/ESTILOS.md` | processo do lote (SKILL.md) |

## O que NÃO é usado
Os estilos E1 a E15 (3D, vidro, HUD, SFX, trilha) são da CineLabs e **não** fazem parte desta ferramenta (decisão do usuário: só cortes e legendas). Os estilos com visual aprovado (`vtool/qualidade.json`) não foram portados; a legenda usa o motor genérico `motor-legendas/` até o usuário apontar qual estilo validado adotar.

## Risco de acoplamento
`enfase.py` importa `palavra.py` e `paleta.py` ao vivo. Se a CineLabs mudar essas assinaturas, a ferramenta quebra. O log `enfase.json` grava o hash dos dois arquivos de cada render para rastrear.
