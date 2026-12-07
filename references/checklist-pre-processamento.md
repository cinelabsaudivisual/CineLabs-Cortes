# Antes de QUALQUER processamento de cortes

Obrigatório em todo vídeo novo e em toda retomada de sessão. O `cortes.py` recusa transcribe, candidates, select, naked e render sem `preflight.json` (comando `preflight`).

## 1. Ler (não de memória: abrir os arquivos nesta sessão)
1. `~/.claude/CLAUDE.md` (se existir nesta máquina), as partes que valem para cortes:
   - padrão de exigência visual (imagem nítida, movimento fluido, conferir em tamanho real e em vídeo);
   - **custo zero** (nenhuma API, crédito ou chave paga);
   - economia de tokens (RTK, subagentes só para leitura mecânica; a conferência de qualidade é do agente principal);
   - FFmpeg compartilhado (`/opt/homebrew/bin/ffmpeg`, versão full);
   - limpeza só depois da aprovação do projeto, com inventário antes;
   - NVMe: tudo em `/Volumes/NVME/...`, clientes em `/Volumes/NVME/CLIENTES & GRAVAÇÕES/<Cliente>/`.
   - A diretriz global de "vídeos com pessoa falando" (3D, liquid glass, HUD, SFX, trilha) **não se aplica** aqui por decisão do usuário: a ferramenta faz apenas cortes e legendas. Registrado, não esquecer.
2. `SKILL.md` da cinelabs-cortes (diretrizes primordiais, perguntas obrigatórias, edições limpa/destaques/naked).
3. `regras.json` (duração, safe zones, legendas liberadas, ênfase).
4. `references/licoes-erros.md` (este registro de erros) e `references/legendas-safezone.md`.
5. `references/rubrica.md` e `references/ponte-cineLabs.md`.

## 2. Ativar as skills (chamar a ferramenta Skill, uma por uma)
Obrigatórias em todo vídeo:
- `ponytail` (sempre a primeira)
- `CineLabs-Cortes`
- `virality` (gancho, primeiros 3 s, checklist de 8 pontos)
- `ig-virais` (múltiplo sobre a mediana, fórmulas de gancho; só método, sem navegar no Instagram sem a pessoa)
- `social-media-skills:hook-writer` (gancho extraído do próprio conteúdo)
- `social-media-skills:captions-and-clipping`
Conforme a etapa: `social-media-skills:viral-reverse-engineering` (nota), `ffmpeg-skill` (exportação/prévia), `antislop-human` (textos que o usuário vai ler).
Fora por regra: skills com crédito, assinatura ou chave paga (opus-clip, openclip, openclips, montage, cutpro, autorender, ghost-editor).

## 3. Registrar
```
cortes.py preflight --proj <pasta> --skills ponytail,CineLabs-Cortes,virality,ig-virais,hook-writer,captions-and-clipping --leu claude-md,skill-md,regras,licoes,rubrica
```
Só então seguir. O comando grava `preflight.json` com data e hora.

## 4. Depois, na ordem
transcribe → candidates → (ler candidates.md, notas e `dur_alvo` em scores.json) → select → review → perguntas obrigatórias (com amostras) → apply --approve → briefing → naked/render → verify.
Edição **naked** não precisa de briefing nem de revisão de legenda.

## 5. Antes de mostrar qualquer arquivo
- Medir: resolução, fps, duração, codecs, loudness, safe zone (`verify`), centralização do rosto.
- Olhar quadros de transição, não só quadros bonitos.
- Se for enviar, prévia de até 25 MB.
- Dizer o que não foi visto nem ouvido.


## Checagem antes de MOSTRAR qualquer corte (acrescentada em 2026-12-06, ver licoes T21 a T28)
1. Li o texto inteiro do corte? Quem e "ele/isso"? Tem setup e payoff? Tem repeticao ou fala do entrevistador que da para tirar? O final fecha a ideia?
2. A frase mais forte esta nos 3 primeiros segundos? Se nao, montar a abertura (`montagem`); se ja esta, nao repetir.
3. Destaques: 5 a 8 que **realmente aparecem** (conferir `enfase.json`), uma ate 3,2 s, tempo vindo de `words.json`, nenhum com menos de 5 letras.
4. Atraso medido de cada destaque contra a palavra da legenda (|atraso| <= 0,15 s).
5. Final no respiro (ou dizer que nao tem). Duracao 20 a 60 s.
6. Safe zone, loudness e 1080x1920 conferidos; o que nao foi visto/ouvido dito por extenso.


## Checagem editorial (2026-12-07)
- [ ] `analise.json` do corte existe e foi gerado por `analisar.py` (nao escrito a mao)
- [ ] 5 a 8 destaques; sem verbo generico, quantificador ou ordinal; sem palavra repetida
- [ ] O destaque dos 3 primeiros segundos e o conceito do gancho (ex.: CEREBRO, nao SEGUNDO)
- [ ] Ultima palavra de cada trecho presente em `words_mont.json` e confirmada por transcricao
- [ ] Sincronia: palavras com DTW >= 80%; `deriva` registrada quando != 0
- [ ] Um corte renderizado e aprovado antes do lote
