---
name: CineLabs-Cortes
description: CineLabs-Cortes, ferramenta SEPARADA da CineLabs (vtool). Transforma um vídeo longo (~35 min) em no mínimo 12 cortes verticais 9:16 de ~60 s, com nota de potencial viral, legenda animada palavra a palavra revisada, safe zone das redes e saída nunca abaixo de 1080x1920. Use para "cortes", "clipes", "tipo OpusClip" ou "reels a partir de episódio longo". NÃO use para edição com a CineLabs (E1 a E15), vinhetas ou motion graphics. Responder em português do Brasil.
---

# CineLabs-Cortes

Ferramenta própria, **independente da CineLabs**. Nunca ler como se fosse a CineLabs, nunca gravar em `/Volumes/NVME/Ferramentas/vtool`. Referências da CineLabs: só leitura, ver `references/ponte-cineLabs.md`.
Pasta: a da própria ferramenta (onde está `iniciar.py`; no Mac do autor, `/Volumes/NVME/Ferramentas/CineLabs-Cortes`). Regras editáveis: `regras.json`. Skills rankeadas: `references/ranking-skills.md`.
Python: o `.venv` da ferramenta (criado por `iniciar.py`; caminho em `scripts/caminhos.py`) com `KMP_DUPLICATE_LIB_OK=TRUE`. `CLI=scripts/cortes.py`.

## PASSO 0, SEMPRE (qualquer IA, antes de qualquer coisa)
1. **Ativar a skill `ponytail` primeiro.** Nada é lido, planejado ou executado antes dela.
2. Rodar `python3 iniciar.py` (Windows: `py -3 iniciar.py`) na pasta da ferramenta. Ele confere o ambiente e instala o que faltar, baixa e liga as skills obrigatórias (`ponytail`, `virality`, `hook-writer`, `captions-and-clipping`, `ig-virais`), atualiza tudo pelo GitHub (self-evolution), sobe o servidor e **abre a interface no navegador** para o usuário começar. Se algo obrigatório ficar faltando, o próprio `iniciar.py` e a interface avisam; não processe nada até resolver.
3. O nome da skill, em qualquer IA, é `CineLabs-Cortes`. Instalação em outra máquina: ver `LEIA-ME-INSTALAR.md`.

## ANTES DE QUALQUER PROCESSAMENTO (bloqueio no código)
`cortes.py` recusa transcribe, candidates, select, review, apply, briefing, naked e render sem `preflight.json` (vale 24 h). Para registrá-lo:
1. Abrir e ler, nesta sessão: `~/.claude/CLAUDE.md` (custo zero, padrão visual, tokens, FFmpeg, limpeza), este `SKILL.md`, `regras.json`, `references/licoes-erros.md` (erros já cometidos e correções), `references/rubrica.md`.
2. Ativar com a ferramenta Skill, **`ponytail` primeiro**: `ponytail`, `CineLabs-Cortes`, `virality`, `ig-virais`, `social-media-skills:hook-writer`, `social-media-skills:captions-and-clipping`.
3. Rodar `cortes.py preflight --proj <pasta> --skills ponytail,CineLabs-Cortes,virality,ig-virais,hook-writer,captions-and-clipping --leu claude-md,skill-md,regras,licoes,rubrica`.
Roteiro completo: `references/checklist-pre-processamento.md`. Todo erro novo vai para `references/licoes-erros.md` no mesmo dia.

## Diretrizes primordiais (do usuário, inegociáveis)
1. **Revisar e corrigir a gramática das legendas, sempre.** Ortografia, acentos, concordância, crase, pontuação, nomes próprios. Dúvida (nome, termo técnico, trecho ambíguo) vira **pergunta ao usuário**, nunca chute. A revisão é por linhas, como no CapCut (`revisao.html`, uma legenda por linha, dúvidas em laranja). `render` é **bloqueado** sem `apply --approve --ids N`.
2. **Resolução nunca abaixo de 1080p.** Saída 1080x1920; fonte com lado curto < 1080 é recusada. Se o recorte exigir ampliação (fonte 1080p vira faixa de 607 px), o relatório mostra o fator e a entrega **diz que não é resolução nativa**.
3. **Safe zones das redes.** Legendas, infográficos, cards, logos e rosto dentro da zona. Perfil `universal` (o mais restritivo) é o padrão; perfis por rede em `regras.json`. `verify` mede a caixa real da legenda e reprova se sair.
4. **Mínimo de 12 cortes por vídeo** (35 min). **Duração flexível: 60 s é o TETO, não a meta.** O corte termina no fim de uma frase e dura o que o tema, o gancho e o potencial de viralização pedirem (mín. 20 s). `candidates` lista os fins possíveis de cada corte; o Claude escolhe com `dur_alvo` (ou `fim_j`) em `scores.json`. Se faltar candidato, relaxa para 15–60 s e avisa; se ainda faltar, parar e dizer.
5. **Reenquadro centralizado, sem atraso**: o narrador fica no centro (filtro centrado, sem zona morta). Medir com o desvio do rosto ao centro antes de entregar.
6. **Legenda sincronizada**: início de palavra ajustado ao ataque da voz e antecipado 0,10 s; sem contadores ou números na legenda.

## PERGUNTAS OBRIGATÓRIAS (antes de qualquer render, em todo vídeo)
Fazer ao usuário, uma vez por vídeo/cliente, e gravar com `cortes.py briefing` (o `render` **recusa** sem `briefing.json`). Nunca assumir a resposta anterior.
1. **Paleta de cores**: preset da CineLabs (`esmeralda-ouro`, `azul-real-ouro`, `gelo-menta`, `vinho-champanhe`… `paleta.listar()`) ou cores do cliente em hex.
2. **Tipo de legenda**: um dos liberados na safe zone (`editorial-highlight`, `retro-typer`, `rolodex-flip`, `smoke-exit`).
3. **Edição**: limpa, com destaques ou as duas.
4. **Fonte da palavra de destaque** (só se houver destaques): padrão CineLabs Anton, Archivo Black, Alfa Slab One ou DM Serif Display. A fonte da legenda é a do tipo escolhido.
5. Que **cortes** entram e, havendo dúvida de grafia, **nomes e termos** do cliente para o glossário.

## Revisão de legendas = tela estilo CapCut (obrigatória)
Dúvida de grafia, nome ou trecho ambíguo vai para `cortes.py revisao-html VIDEO --proj P --ids N... --sugestoes S.json` (gera `revisao_tela.html` + vídeos 640 px em `revisao_tela/`). Mostra o vídeo do corte, uma legenda por linha, ▶ por linha, edição no próprio texto, dúvidas em laranja com a sugestão. O usuário baixa `edits.json`; aplicar com `apply --edits ... --approve --ids`. Não recriar `revisao.json` com `review` depois da primeira vez (apaga o que já foi aprovado).

## Dois modos de edição (`render --edicao limpa|destaques`, padrão em `regras.json > edicao.padrao`)
1. **EDIÇÃO LIMPA**: reenquadramento 9:16 + legenda revisada. Escolhas: tipo de legenda (`--legenda`), cor (`--cor` ou `--paleta` da CineLabs). Sem recorte da pessoa, sem palavra atrás, sem zoom.
2. **EDIÇÃO COM DESTAQUES**: tudo da limpa + palavras de destaque atrás do narrador (regra CineLabs) + zoom in e zoom out de ênfase.
Saída: `corte_NN_limpa.mp4` ou `corte_NN_destaques.mp4`.

**Tipos de legenda** (7 no motor; `references/legendas-safezone.md`): só entram os que respeitam a safe zone, com tamanho ajustado: `editorial-highlight` (1,0), `retro-typer` (0,85), `rolodex-flip` (0,7), `smoke-exit` (0,7). `pop-sticker`, `paper-plane` e `explosive-breakup` estão **bloqueados** (passam da zona); `--forcar` só com aceite do usuário. Perguntar ao usuário o tipo, a cor/paleta e a fonte antes do lote.

## Fluxo
1. `transcribe VIDEO --proj P --glossario glossarios/<cliente>.txt` (cria o glossário do cliente: errado|certo).
2. **Carregar as skills `virality`, `social-media-skills:hook-writer` (e `ig-virais` se houver contas de referência) com a ferramenta Skill** e aplicar `references/rubrica.md`. Em seguida `candidates --proj P`, ler `candidates.md` **inteiro** e gravar `scores.json` `{id:{nota,motivo}}` pela rubrica de `references/rubrica.md` (gancho nos 3 primeiros segundos, fala ao espectador, curiosidade verdadeira, ideia completa, ausência de merchan, **risco de afirmação de saúde** no motivo). As palavras de destaque seguem o mesmo arquivo.
3. `select --proj P` (>=12). Mostrar o ranking ao usuário com nota e motivo.
4. `review --proj P --glossario ...`, fazer a **revisão gramatical linha a linha em `revisao.json`**, listar ao usuário o que foi trocado e **perguntar** as dúvidas. Depois `apply --edits E.json --approve --ids ...`.
5. `render VIDEO --proj P --id N` por corte: reenquadra, legenda, normaliza áudio (−14 LUFS) e roda `verify`.
6. Entrega: lista com cada corte, nota, duração, resolução, fator de ampliação, loudness, safe zone, avisos de rosto. Dizer o que **não** foi visto/ouvido.

## Palavra de destaque atrás do narrador + zoom (scripts/enfase.py)
Regras lidas da CineLabs em tempo de execução (`references/ponte-cineLabs.md`): palavra 30–55% coberta, pior letra ≥ 30% visível, tudo dentro da safe zone, cor da paleta CineLabs (`regras.json > enfase.paleta`, 15 presets ou cores do cliente), fonte a escolher (`enfase.fonte`, padrão Anton).
- **Quando há palavra de destaque, há zoom** (decisão do usuário). Alternam: *punch* (zoom in rápido, segura, zoom out suave), *push* (aproximação lenta e zoom out rápido no fim) e *recuo* (zoom out da pessoa, que volta com zoom in).
- **Recuo**: num close vertical a cabeça cobre o centro e começa em y≈200, acima da safe zone, e nenhuma palavra legível cabe (medido: pior letra ≈ 0%). A pessoa recua (0,9 a 0,72, ancorada na base, fundo desfocado) para abrir espaço, e o encaixe da CineLabs é refeito. Palavra que não passa mesmo com recuo é **descartada**, nunca entregue ilegível.
- **Escolha das palavras**: eu escolho por sentido (conceito dito, 1 a cada ~8 s, mín. 6 s entre elas) e gravo `corte_NN/destaques.json` `[{"texto","de","ate"}]`; sem o arquivo, entra a escolha automática (palavras-chave com 6+ letras).
- Custo medido por corte de 60 s: recorte da pessoa ~60 s + composição ~15 s.

## Reenquadro (scripts/reframe.py)
Recorte lateral seguindo o rosto. Detecta **cortes de câmera** (o enquadramento não desliza de um plano para outro; conferido contra o `ffmpeg`), **vários rostos** (centraliza o grupo quando cabe em 80% do recorte; senão segue o falante ativo, com histerese), modelo de rosto automático (curto para close, longo para plano aberto) e zona morta para a câmera não tremer. `regras.json > resolucao.modo`: `vertical` (1080x1920, ampliado 1,78x) ou `nativo` (606x1080, sem ampliar).

## Medidas (EP 07, 2026-12-06)
Transcrição ~3 min/32 min. Por corte de 60 s: reenquadro ~35 s, recorte da pessoa ~60 s, composição ~15 s, legenda ~120 s ≈ 4 a 5 min. Medido no corte #18 completo (reenquadro + recorte + palavras + legenda + áudio + verificação): **261 s (4 min 21 s)**. Lote de 12 ≈ 52 min (projeção linear, não medida). **Regra herdada da CineLabs: acima de 20 min de render, avisar o tempo e pedir aprovação antes de rodar o lote.**

## Limites conhecidos
- Se o corte abre com um plano anterior (corte de câmera nos primeiros 0,8 s, como no #18: 0,5 s da câmera anterior), o início deve ser aparado; ainda não é automático.
- *Recuo* troca o cenário real por fundo desfocado e escurecido durante a palavra: decisão visual que o usuário precisa aprovar.
- Punch/push (zoom sem recuo) só entram quando a palavra cabe sem recuo; nos closes do EP 07 todas as 5 palavras usaram recuo 0,9.
- Vários rostos: o falante ativo é estimado pelo movimento da boca e **não foi validado contra um falante conhecido**. O `render` avisa e grava `reenquadro.json`; correção manual em `corte_NN/falante.json` (`[{"de":s,"ate":s,"x":0..1}]`).
- Safe zone é **estimada** (nenhuma rede publica pixels); conferir no preview do app antes de publicar.
- Legenda usa o motor genérico `captions` (cópia em `motor-legendas/`); estilos validados da CineLabs ainda não adotados.
- Escopo (decisão do usuário): só **cortes e legendas**. Sem 3D, liquid glass, HUD ou SFX. Não aplicar o piso de motion da CineLabs aqui.
- Trabalho e saída: o vídeo bruto é lido no lugar de origem (link simbólico, nunca copiado nem alterado). Todo o trabalho fica em `trabalho/<projeto>/` dentro da ferramenta; os cortes finais ficam todos numa pasta só (`cortes_prontos`, sem subpasta por corte). Ao fim, a ferramenta pergunta onde salvar (Finder/Explorer), copia os finais para lá, confere os tamanhos e só então apaga `trabalho/<projeto>/` e a cópia do upload. Nada fica gerado dentro das pastas de cliente nem de `exemplos/`.


## Terceira edicao: NAKED (so o corte)
- Comando: `cortes.py naked "<video>" --proj <pasta>` (todos os selecionados, na ordem do ranking) ou `--id N`.
- Saida: `<proj>/naked/NN_corte_II_notaXX_naked.mp4` + `naked/indice.json` (posicao no ranking, nota, inicio/fim na fonte, motivo).
- 9:16 1080x1920 com rastreio de rosto; sem legenda, destaque ou zoom; audio original sem normalizar (a CineLabs trata depois).
- Nao precisa de briefing nem de revisao de legenda. Medido: ~23 s por corte (12 cortes ~5 min).
- Pergunta obrigatoria de edicao passa a ter 3 opcoes: naked, limpa, destaques (ou todas).


## Abertura montada e destaques medidos (2026-12-06, licoes T21 a T28)
- `cortes.py montagem VIDEO --proj P --spec montagem_spec.json --glossario G`: monta o corte por TRECHOS (`[["frase inicial","frase final"], ...]`, na ordem desejada), com a frase mais forte como abertura de 2 a 5 s e tangentes/repeticoes removidas. Gera `corte_NN/fonte.mp4`, `words_mont.json` e `montagem.json`; o `render` usa isso sozinho. So montar quando a frase forte esta no meio do corte; se o corte ja abre nela, nao repetir.
- Destaques: gravar so `corte_NN/pool.json` (lista de 14 a 20 palavras por prioridade, sem tempos, com 5+ letras). O `render` pega o tempo em `words.json`, mede o encaixe, escolhe 5 a 8 e **bloqueia se aparecerem menos de 5**.
- Antes de mostrar qualquer corte: `references/checklist-pre-processamento.md`, secao "Checagem antes de MOSTRAR".


## Inteligencia editorial, limites e sincronia (rodada 2026-12-07; erros T37 a T49 em `references/licoes-erros.md`)
Ordem obrigatoria por corte, sem pular etapa:
1. **Montar** (`montagem`): cada entrada e saida de trecho e testada por transcricao (`_refinar`: pausas e vales de energia candidatos ate 2,6 s do tempo bruto; fica o que confirma as 2 primeiras e 2 ultimas palavras). A pausa de fim tem de vir depois de 30% do corpo da ultima palavra (nunca cortar a palavra-chave). `deriva` corrige o tempo bruto quando o Whisper erra mais de 0,5 s. Conferir sempre se a ultima palavra da frase esta em `words_mont.json`.
2. **Analisar** (`scripts/analisar.py corte_NN/words_mont.json corte_NN --assunto "..."`): `claude -p` propoe e critica; validacao deterministica (palavra no texto, 5+ letras, fora da lista proibida: quantificadores, ordinais, verbos genericos, imperativos, mesma raiz). Gera `analise.json`, `analise.md` e `pool.json` (lista de palavras por prioridade + reserva). Sem login (`claude auth login`) gera `analise_pedido.txt` e `--resposta` valida. O `render` bloqueia sem `analise.json`.
3. **Regras de escolha**: 5 a 8 destaques por corte (regra do usuario); conceito afirmado/negado acima de modificador (segundo cerebro = CEREBRO); a entidade central do corte (AUTISTA, INTESTINO) e candidata forte; o destaque dos 3 primeiros segundos e o de maior importancia que cabe; a mesma palavra nao repete no corte (so se faltar para 5); sem verbo generico.
4. **Renderizar um corte, mostrar, so entao o lote.** Lote acima de 20 min: avisar e pedir aprovacao. Testar so o corte que falhou; rodar o lote completo uma vez.
5. **Sincronia**: o alinhamento (`ajustar_tempos`) usa o DTW de cada trecho sem depender do tempo bruto, com sanidade (ordem crescente, sem 3+ palavras em 0,35 s); palavras sem DTW ficam entre ancoras. No #1 passaram de 35 para 72 de 83 palavras alinhadas.
6. **Antes de mostrar**: `verify` (safe zone), bordas (inicio, fim em silencio), loudness, destaques (>=5, o primeiro nos 3 s) e dizer o que nao foi visto nem ouvido.
7. **Processos**: nada de `nohup ... &` (log vazio); rodar em primeiro plano com timeout ou `run_in_background` da propria ferramenta.
