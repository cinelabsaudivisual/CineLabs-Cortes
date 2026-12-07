# CineLabs-Cortes

> [English version](README.md)

Ferramenta local e gratuita que transforma um vídeo longo em cortes verticais 9:16 com legenda palavra a palavra, nota de potencial viral e revisão de gramática. Também é uma skill de IA chamada **CineLabs-Cortes**.

```bash
git clone https://github.com/cinelabsaudivisual/CineLabs-Cortes.git
cd CineLabs-Cortes
python3 iniciar.py      # Windows: py -3 iniciar.py
```

> Este repositório não inclui os GIFs de exemplo da interface (`ui/exemplos`, ~600 MB, com conteúdo de cliente). Sem eles a interface mostra "gerando exemplo…" nas opções de legenda. O ZIP completo é distribuído à parte.


Transforma um vídeo longo em cortes 9:16 (1080×1920) com legenda palavra a palavra, nota de potencial viral e revisão de gramática.

## Instalar e abrir
1. Descompacte o ZIP numa pasta com bastante espaço livre (a pasta `ui/exemplos/gifs` ocupa ~600 MB).
2. Dê dois cliques em **Iniciar CineLabs-Cortes**:
   - macOS: `Iniciar CineLabs-Cortes.command` (se o macOS bloquear: clique com o botão direito › Abrir).
   - Windows: `Iniciar CineLabs-Cortes.bat`.
   - Linux ou terminal: `python3 iniciar.py`.
3. Na primeira vez ele instala sozinho o que faltar (internet necessária, pode levar 10–30 min por causa do PyTorch e do modelo de voz) e abre a interface no navegador (`http://127.0.0.1:8766/`). Nas próximas vezes abre em segundos.

## O que o `iniciar.py` faz toda vez
1. Lembra a IA de ativar a skill **ponytail** antes de tudo.
2. Confere e instala: Python 3.10+, bibliotecas (`.venv`), FFmpeg, Node 18+, motor de legendas, Whisper + modelo, yt-dlp, Chrome/Edge/Chromium, recorte da pessoa (RobustVideoMatting).
3. Confere, baixa do GitHub e liga as skills obrigatórias em cada IA instalada (Claude, Codex, `.agents`): `ponytail`, `virality`, `hook-writer`, `captions-and-clipping`, `ig-virais`, e a própria **CineLabs-Cortes**.
4. Atualiza tudo pelo GitHub (skills, RobustVideoMatting, bibliotecas Python, yt-dlp). Se uma atualização quebrar as bibliotecas, volta ao estado anterior. Sem internet, avisa e segue.
5. Sobe o servidor e abre a interface. Falta algo obrigatório: a interface mostra um aviso no topo.

`python3 iniciar.py --verificar` só confere, sem instalar. `--sem-atualizar` pula as atualizações. `--sem-abrir` não abre o navegador.

## Requisitos que o instalador não consegue cumprir sozinho
- **CLI do Claude** com login (notas virais e revisão gramatical usam o plano do próprio Claude, sem custo extra): https://claude.com/claude-code
- **macOS:** Homebrew (https://brew.sh) para instalar FFmpeg, Node, Whisper e yt-dlp. **Windows:** winget (já vem no Windows 11). **Linux:** instale ffmpeg, node, whisper.cpp e yt-dlp pelo gerenciador da distribuição (precisa de sudo).
- Windows e Linux **não foram testados**; o caminho de instalação existe no código, mas só o macOS foi executado de ponta a ponta.

## Usar em qualquer IA
O nome da skill é **CineLabs-Cortes**. O instalador a liga em `~/.claude/skills`, e em `~/.codex/skills` e `~/.agents/skills` quando essas pastas existem. Peça à IA: "use a skill CineLabs-Cortes".

## Licenças
Motor de legendas `captions` (MIT). RobustVideoMatting (GPL-3.0, clonado do GitHub na instalação, não incluído no ZIP). Skills de terceiros são baixadas dos repositórios originais; cada uma segue a própria licença.
