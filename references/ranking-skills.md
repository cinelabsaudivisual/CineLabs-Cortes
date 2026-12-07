# Ranking de skills da CineLabs-Cortes

Critério: o que foi **testado de fato** no EP 07 (2026-12-06) pesa mais que o que só está descrito na skill. Custo zero em tudo.
Esta ferramenta é **separada da CineLabs (vtool)**. Nada aqui altera, depende ou grava na CineLabs. A CineLabs só serve de referência de leitura para estilos de legenda, ver `ponte-cineLabs.md`.

| # | Etapa | Skill / ferramenta | Situação | Papel |
|---|---|---|---|---|
| 1 | Transcrição | `whisper-cli` + `ggml-small` + VAD Silero (local) | Testado: 5 min em 26 s, 32 min em ~3 min | Palavras com tempo e confiança (`-ojf`) |
| 2 | Corte e seleção | `scripts/cortes.py candidates/select` + rubrica do Claude (apoio: `virality`, `hook-writer`, `captions-and-clipping`) | Testado: 20 candidatos, 12 selecionados | Janelas de 52 a 70 s no fim de frase, pré-nota mecânica, nota final por leitura |
| 3 | Reenquadramento 9:16 | OpenCV + MediaPipe (modelos curto e longo, escolha automática) | Testado: 1 rosto, corte de câmera (bate com `ffmpeg`) e plano com 3 pessoas | Recorte lateral, vários rostos, falante ativo, sem deslizar entre planos |
| 4 | Legenda animada | Cópia própria do motor `captions` (`motor-legendas/`), estilo `editorial-highlight` | Testado: safe zone aprovada em 8 amostras | Palavra a palavra, palavra-chave em tarja |
| 5 | Revisão das legendas | `revisao.html` (linhas estilo CapCut) + revisão gramatical do Claude | Testado: porta bloqueia render sem aprovação | Gramática, nomes e dúvidas |
| 6 | Áudio | `ffmpeg loudnorm` (−14 LUFS, pico −1,5 dBFS) | Testado: −14,4 LUFS | Padrão de Reels |
| 7 | Safe zone | `verify` mede a caixa real da legenda contra a zona | Testado | Prova objetiva, não só olhar |
| 8 | Análise de gancho | `virality`, `viral-reverse-engineering` | Método, não ferramenta | Critério da nota |
| 9 | Publicação | `socialclaw`, `postiz` | Fora do fluxo; só com confirmação | |

## Fora (regra de custo zero ou autenticação)
`social-media-skills:opus-clip` (serviço pago), `openclip:*`, `openclips:*`, `montage:*`, `cutpro`, `autorender:*` (MCP com autenticação/nuvem), `ghost-editor` (desinstalado por decisão do usuário), `lemo-opuscar` (não é clipador).

## Lacunas conhecidas
- Falante ativo por movimento da boca: implementado e testado em plano com 3 pessoas, mas **sem verdade de campo** para confirmar quem falava. O render avisa e aceita correção manual.
- Nota de viralização é leitura fundamentada, não previsão medida.
- Legendas: o motor é o genérico `captions`. Estilos validados da CineLabs ainda não foram adotados (ver `ponte-cineLabs.md`).
