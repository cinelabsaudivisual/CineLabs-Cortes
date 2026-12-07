# Rubrica de nota e de palavras de destaque

Antes de dar nota ou escolher palavras, **carregar com a ferramenta Skill**: `virality`, `social-media-skills:hook-writer` e, quando houver contas de referência, `ig-virais`. Dizer na entrega que foram carregadas (e quais critérios vieram de cada uma).

## Nota do corte (0 a 100), critérios vindos das skills
| Critério | Origem | Como aplico num corte de podcast |
|---|---|---|
| Algo acontece nos 3 primeiros segundos; primeira palavra falada em até 0,5 s e é o assunto, não enchimento ("Sim.", "Então", "Né") | virality, regra 1 e checklist 6 | Início do corte = primeira frase com conteúdo; apara o resto. Abertura de enchimento tira pontos |
| Fala do espectador, não de si ou do assunto em geral ("você", "seu filho") | virality, regra 2 | Mediana 5.186 views vs 3.930 (amostra de UMA conta de IA, não validada para saúde em PT-BR) |
| Palavra de curiosidade ou contra a corrente (mito, nunca, não, ninguém) | virality; hook-writer (curiosidade, contrário) | Conta ponto, sem inventar |
| Gancho **extraído do conteúdo**, específico e verdadeiro; o corte entrega o que o gancho promete | hook-writer, passos 2 e 5 | Sem isca: se a promessa não é paga dentro do corte, perde nota |
| Cabe inteiro: a ideia abre e fecha dentro de ~60 s | minha rubrica | |
| Tema regulado/saúde: sem alarmismo nem promessa terapêutica | hook-writer (casos de borda) | Afirmação forte sem contexto vai com aviso e perde nota |
| Funciona no mudo: legenda e palavra de destaque lidas sem som | virality, checklist 7 | Garantido pelo motor de legendas |

`hookscore.py` (da `ig-reels`, usado pela `ig-virais`) foi testado nos 20 candidatos do EP 07 e deu **FRACO em todos** (penaliza a frase longa da fala): não serve como nota aqui, só como lembrete de que o início do corte deve ser uma frase curta e concreta.

## Palavras de destaque (nenhuma das 3 skills escolhe isso; critério derivado delas)
Escolher, por sentido da fala, na ordem:
1. palavra que **nomeia o espectador** ou o que é dele (PAI, MÃE, FILHO, SUA PELE);
2. palavra de **negação ou contraste** que vira a frase (NUNCA, NÃO, MITO);
3. **substantivo concreto** que carrega a ideia (MAÇÃ, LIMÃO, INTESTINO), nunca verbo solto ou abstração;
4. palavra que **cai no instante falado**, aparecendo junto da voz;
5. no máximo 1 a cada ~8 s, mínimo 6 s entre elas; nunca número sem fonte real.
