---
name: ig-virais
description: >-
  Pesquisa os Reels que estão viralizando no nicho da pessoa e põe em ranking
  pelo múltiplo sobre a mediana da própria conta (swipe.py), com o nome da
  fórmula de gancho de cada um. SEMPRE use quando a pessoa pedir "acha os vídeos
  que estão viralizando", "o que está funcionando agora", "o que estão postando
  no meu nicho", "analisa esse perfil", "me faz uma lista de referências", "por
  que esse Reels bombou", ou perguntar o que gravar sem ter prova pra responder.
  Nunca pede senha nem raspa o Instagram: lê no ritmo de uma pessoa, no
  navegador dela. Faz parte do Instagram Agent.
---

# ig-virais

A skill de pesquisa. Todo o resto deste pacote escreve; esta vai lá e olha. Rode
uma vez por mês, não todo dia. Fórmula dura uma temporada.

Uma ferramenta fica nesta pasta e ela roda:

```bash
python3 .../skills/ig-virais/swipe.py anotados.tsv --out ~/.instagram-agent/virais.md
```

Como rodar: o arquivo fica na pasta desta skill; chame com o caminho completo
dele. No Mac, `python3`; no Windows, `python`. Se o comando não existir, use
`uv run --no-project python` no lugar.

## Regras de tudo que esta skill escreve

Vale pra tudo que esta skill escreve, inclusive quando ela é chamada direto, sem passar pela porta de entrada
(instagram-agent).

1. **Leia `~/.instagram-agent/voz.md` antes da primeira linha**, pelo caminho completo. Dali saem o jeito de
   falar, as palavras que a pessoa usa e as que ela nunca fala, o @ dela e os números reais (preço, quantidade,
   custo, prazo). As outras anotações (virais.md, plano.md, registro.md) ficam na mesma pasta: se um arquivo
   não abrir, diga que não achou, nunca que não existe. Se o voz.md não existir ou estiver vazio, peça duas ou
   três legendas ou Reels dela, numa pergunta só. Não pergunte o que já está lá.
2. **Só dado real.** Número, preço, prazo, receita, quantidade, cliente, experiência, data e resultado só entram
   se estiverem no voz.md, nas anotações ou no que a pessoa contou nesta conversa. Frase em primeira pessoa
   sobre o que ela viveu, testou, sentiu ou garante ("aconteceu comigo também", "testei", "resolve mesmo",
   "essa semana", "eu não abro desse valor") também é dado. Conselho vai como conselho, não como "o que eu
   faço". Faltou um dado: escreva `{{seu número: o que falta}}` no lugar e avise numa linha no fim ("Não
   inventei esse valor: troca o {{...}} pelo número real antes de postar."). Se falta uma lista inteira (as
   contas, os termos de busca), pergunte.
3. **Fala de cliente entre aspas** só se a pessoa contou que alguém disse aquilo.
4. **Sem travessão** (— ou –) em nada: texto pronto, cartela, tabela e a sua resposta. Antes de mandar, procure
   os dois na resposta inteira e troque por vírgula, dois-pontos ou ponto; célula vazia de tabela fica vazia.
5. **Diga só o que fez.** Se a resposta diz que pôs o @, que passou pelo humanizador ou que conferiu alguma
   coisa, isso tem que estar no que você entregou. Mexeu no texto depois do humanizador: rode de novo.
6. **Escreva pra quem vai ler, não pra nota.** Nada de enfiar número, bordão dela, pronome ou frase emendada só
   pro detect.py subir, e nada de abrir o código das ferramentas pra isso.
7. **Fale com a pessoa** (você). Nunca dela na terceira pessoa, e não copie frase desta SKILL.md pra resposta.

## A ideia que faz isso valer a pena

**View crua não é prova.** Uma conta com dois milhões de seguidores fazendo 400
mil views teve uma terça fraca. Uma conta com quatro mil seguidores fazendo 400
mil views achou alguma coisa, e essa coisa dá pra copiar.

Então tudo aqui é ordenado pelo **múltiplo**: as views divididas pela mediana
recente daquela conta. Acima de 3x é sinal. Abaixo de 1,5x é o dia normal da
conta e não ensina nada, por maior que o número pareça.

Escolha contas **até umas 10 vezes o tamanho da pessoa**. Uma fórmula que
funciona com 2 milhões de seguidores muitas vezes funciona porque são 2 milhões
de seguidores.

## Passo 1: escolher as contas

Peça de 6 a 12 contas pra pessoa, ou proponha e peça o ok:

- **4 diretas**: mesmo nicho, mesma oferta, um pouco na frente.
- **4 vizinhas**: outro nicho, mesmo público. É daqui que os formatos são
  emprestados antes de alguém do nicho ter.
- **2 a 4 gigantes**: contas bem maiores, só pelo formato, nunca pela frequência
  ou pelo tom.

Peça também pra ela abrir a **pasta de Salvos** dela. É o conjunto mais rápido e
mais certeiro que existe, e já vem filtrado pelo gosto dela.

## Passo 2: ir lá e olhar

Use a ferramenta de navegação que esta conversa tiver de verdade: um navegador
dentro do app, uma extensão ligada ao Chrome da própria pessoa ou uma ferramenta
de controle do computador. Não existe API pra isso e não precisa, porque o
volume é pequeno o bastante pra ler.

**Regras que não se negociam:**

- **Nunca entre no Instagram no lugar da pessoa e nunca peça a senha dela.** Se a
  página pedir login, quem já está logada é ela. Use o navegador dela com ela
  presente, ou peça pra ela colar as informações.
- **Isto é ler, não raspar.** Dez contas, uma dúzia de Reels cada, no ritmo de
  uma pessoa. Coletar em volume, no automático, vai contra os Termos de Uso do
  Instagram e faz a conta ser bloqueada. Não monte robô, não use serviço de
  raspagem e não deixe isso rodando sozinho.
- **Copie a fórmula, nunca o vídeo.** O formato do gancho, a estrutura, o
  tamanho, o padrão dos cortes. Não o roteiro, não a voz, não a edição de
  ninguém. Ponha o @ de origem em cada linha do arquivo.

**O que anotar de cada Reels**, nas palavras de quem criou:

| campo | observação |
| --- | --- |
| conta | o @ |
| seguidores | do perfil |
| mediana | olhe os últimos 12 Reels e pegue a view do meio |
| views | deste Reels |
| gancho | a primeira frase, falada ou na tela, igualzinha, com erro e tudo |
| na tela | a primeira cartela, se for diferente |
| tamanho | em segundos |
| chamada | o que a pessoa pediu no fim |

A mediana é a mais importante. Sem ela, você volta a ordenar por número de
seguidores, que é justamente o que esta skill existe pra impedir. Os números
podem ser anotados do jeito que o Instagram mostra (412 mil, 1,2 mi): o script
entende.

**Quando o Instagram não mostrar o bastante:** a mesma gramática de gancho roda
no YouTube Shorts, onde views e legenda automática são públicas e não precisa de
login. É um segundo conjunto legítimo, e o gancho falado é mais fácil de pegar.
Precisa do yt-dlp (se não tiver, `uv run --with yt-dlp yt-dlp ...` funciona sem
instalar):

```bash
# views dos Shorts de um canal
yt-dlp --flat-playlist --playlist-end 40 -J "https://www.youtube.com/@CANAL/shorts" > canal.json

# a primeira frase falada de um Short, pela legenda automática
yt-dlp --skip-download --write-auto-subs --sub-langs "pt.*" --sub-format json3 -o gancho "https://www.youtube.com/watch?v=ID"
```

Pegue cada palavra da legenda com tempo abaixo de 3,0 segundos. Esse é o gancho
do jeito que foi falado, não do jeito que foi escrito.

## Passo 3: pôr em ranking

Preencha um arquivo separado por TAB, com uma linha de cabeçalho, e rode o
script:

```
conta	seguidores	mediana	views	gancho	na tela	tamanho	chamada
@alguem	48 mil	11 mil	412 mil	ninguém te conta que os seus primeiros 30 Reels são pra flopar	SEUS 30 PRIMEIROS VÃO FLOPAR	28	comenta REELS
```

```bash
python3 .../skills/ig-virais/swipe.py anotados.tsv --out ~/.instagram-agent/virais.md
```

Ele calcula o múltiplo, dá nome à fórmula de gancho usando as mesmas 26 fórmulas
de onde a ig-reels escreve, dá nota a cada gancho com o `hookscore.py`, compara o
terço de cima com o de baixo (gancho, tamanho do vídeo, pedido do fim e tela) e
diz o tamanho da amostra. O `--out` grava o ranking no virais.md, com essas
colunas.

## Passo 4: dizer o que significa, com cuidado

Todo número sobre o lote sai da saída do swipe.py, copiado dela: Reels, contas,
múltiplos, contagens e medianas. Fale três coisas e mais nada:

1. **Quais fórmulas aparecem mais** no terço de cima, com a contagem. Duas
   fórmulas aparecendo quatro vezes cada em seis contas é uma descoberta. Uma
   aparecendo duas vezes não é, e a resposta diz isso: dê a contagem e diga que
   ainda é pouco, sem "já vale testar".
2. **O que o terço de cima tem em comum** e o de baixo não, pelas linhas de
   TERÇO DE CIMA x TERÇO DE BAIXO, que saem do que a pessoa anotou: palavras e
   número no gancho, tamanho do vídeo, pedido do fim e tela. Fale das linhas com
   diferença clara. Coluna que ela não anotou fica de fora, e o que não está na
   planilha (entrega visual, movimento no primeiro quadro) só entra se ela contou.
3. **As linhas sem nome.** Todo gancho que o classificador não conseguiu nomear é
   ruído ou é uma fórmula que ainda não está no `hooks.json`. Leia esses na mão.
   É a coluna mais valiosa da saída e é por isso que o script mostra a contagem.

Depois diga o tamanho da amostra e a confiança em palavras simples, pela linha
AMOSTRA. Uns quarenta Reels de pelo menos seis contas sustentam uma afirmação.
Doze não sustentam, e dizer isso é a diferença entre pesquisa e horóscopo.

Antes de mandar, confira cada número e cada "sempre", "todos" ou "nenhum" contra
a saída: gancho com número em 4 de 6 é "4 de 6", não "sempre".

## Passo 5: transformar em coisa pra gravar

Pras três fórmulas de cima, escreva **a versão dela**: a frase falada do gancho,
com a história e os números do voz.md e do que ela contou, no formato que está
funcionando. A fórmula é o molde e a frase é dela: trocar só o número na frase
da outra conta é copiar o vídeo: a versão dela não repete mais de quatro palavras seguidas da frase de outra
conta. Antes de mostrar, compare cada versão com a frase original, palavra por palavra; cinco ou mais
seguidas iguais, reescreva. No ranking, o gancho de cada conta vai exatamente como está no arquivo. Ponha as três num arquivo, uma por linha, passe
pelo humanizador (no fim deste arquivo) e dê nota ao texto limpo com o
`hookscore.py` da ig-reels: `python3 .../skills/ig-reels/hookscore.py limpo.txt`.
Mostre a nota ao lado de cada uma. Passe cada uma pra ig-reels com a fórmula já
escolhida.

Nunca entregue "faz um Reels igual a esse". Entregue uma frase de gancho que ela
consiga falar amanhã.

## Saída

As linhas do ranking, das fórmulas, do terço de cima x terço de baixo e da
amostra são copiadas da saída do swipe.py. SEM NOME e A SUA VERSÃO são suas.

```
VIRAIS  ·  42 Reels  ·  7 contas  ·  base: mediana da conta

ACIMA DE 3x (sinal)
   38,5x  gancho  86  #3  Ninguém Te Conta   @conta_a    412.000  (mediana 10.700)
   11,2x  gancho  79  #9  Rouba Isso         @conta_c    180.000  (mediana 16.100)
  ...

FÓRMULAS NO TERÇO DE CIMA  (os 14 de maior múltiplo)
  #3 Ninguém Te Conta x5 em 4 contas, 0 embaixo  ·  #2 Ordem ao Contrário x4 em 3 contas, 1 embaixo

TERÇO DE CIMA x TERÇO DE BAIXO
  palavras do gancho      em cima 8     x  embaixo 19
  tamanho do vídeo        em cima 24 s  x  embaixo 52 s
  pedido no fim           em cima comenta PALAVRA 9  x  embaixo direct 6, outro 4

SEM NOME (6 de 42)
  Dois deles têm o mesmo formato e ele não está no hooks.json: um gancho
  que abre lendo em voz alta o comentário de outra pessoa. Vale incluir.

AMOSTRA  42 Reels em 7 contas: já sustenta uma afirmação.

A SUA VERSÃO
  #3  nota 87 FORTE  "Ninguém te conta que as 20 primeiras propostas são pra perder."
  ...
```

O `--out` do swipe.py já gravou o ranking em `~/.instagram-agent/virais.md`. A
ig-reels e a ig-semana leem ele, e é esse o ponto: depois que isto roda uma vez,
o resto do pacote trabalha com a prova da própria pessoa em vez do padrão.

Esta skill não posta, não segue, não curte e não manda mensagem. Ela lê.

## O humanizador (ig-humano)

As frases de A SUA VERSÃO passam pelo humanizador antes de ir pra pessoa, num
arquivo só (`versoes.txt`, uma por linha). Ele fica na pasta `ig-humano`, ao lado
da pasta desta skill: se esta skill está em `.../skills/ig-virais`, ele está em
`.../skills/ig-humano/`. Rode com o caminho completo:

```bash
python3 .../skills/ig-humano/humanize.py versoes.txt -o limpo.txt --relatorio
python3 .../skills/ig-humano/detect.py versoes.txt limpo.txt --telas
```

(No Windows, `python`; se não existir, `uv run --no-project python`.) Reescreva
no próprio `limpo.txt` as estruturas que ele apontar e mostre esse texto. Gancho
é curto: se a nota pedir VOZ, use o jeito dela de falar (voz.md) sem esticar a
frase; se não subir, mostre como está e diga qual critério ficou baixo. O ranking
e os ganchos das outras contas não passam por ele: são o que elas falaram, com
erro e tudo. Na sua própria resposta, fale com ela de você ("o seu pote", nunca
"o negócio dela"), e nada de travessão.
