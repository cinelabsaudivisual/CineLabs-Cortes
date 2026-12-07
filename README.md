# CineLabs-Cortes

**Turn one long video into ready-to-post vertical clips (9:16, 1080×1920) with word-by-word captions, a viral-potential score and a grammar review.**
Free, local, no subscription. Works as a web app on your computer and as an AI skill named **CineLabs-Cortes** (Claude, Codex and other agent tools that read `SKILL.md` skills).

> [Versão em português](README.pt-BR.md) · Language support today: **Portuguese (Brazil)** for transcription, captions and scoring. See [Limitations](#limitations).

## Quick start

```bash
git clone https://github.com/cinelabsaudivisual/CineLabs-Cortes.git
cd CineLabs-Cortes
python3 iniciar.py        # Windows: py -3 iniciar.py
```

Or download the full package (includes the UI example GIFs) from the [Releases page](https://github.com/cinelabsaudivisual/CineLabs-Cortes/releases), unzip it and double-click **Iniciar CineLabs-Cortes** (`.command` on macOS, `.bat` on Windows).

The first run installs whatever is missing (10–30 min, mostly PyTorch and the speech model) and opens the interface at `http://127.0.0.1:8766/`. Later runs open in seconds.

> The repository itself does not ship the UI example GIFs (`ui/exemplos`, ~600 MB). Without them the caption options show "gerando exemplo…" until examples are generated. The release ZIP includes them.

## What it does

1. **Input:** upload a video file or paste a YouTube link (`yt-dlp`). The original file is only ever read, never copied or altered. Sources below 1080p on the short side are refused.
2. **Transcription:** local Whisper (`whisper.cpp`, `small` model), word timings, optional per-client glossary.
3. **Clip finding:** candidate windows are built from the transcript, then **scored for viral potential** (hook in the first 3 seconds, speaks to the viewer, curiosity, complete idea, safety, works on mute). At least **12 clips** per ~35 min video, **20–60 s** each: 60 s is a ceiling, not a target, and every clip ends on a sentence boundary.
4. **Ranking screen (OpusClip-style):** every clip gets a score, a short "why", per-criterion bars and a risk note, so you choose which ones to render.
5. **Caption review, CapCut-style:** one caption per line with a play button per line. The grammar pass (spelling, accents, agreement, punctuation, proper nouns) never changes anything silently; doubtful lines are shown in orange with a suggestion. Rendering is **blocked until you approve**. What you edit is what appears in the video.
6. **Rendering** with your choices of palette, caption style and font, in three editions:
   - **Naked:** the clip, reframed to 9:16, nothing else.
   - **Clean:** reframed + animated word-by-word captions.
   - **Highlights:** clean + big keywords placed **behind the speaker** (person cut-out with RobustVideoMatting) + punch / push / pull-back zooms.
7. **Delivery:** loudness normalised to −14 LUFS, a verification step measuring the real caption box against social-media safe zones, then a native folder picker (Finder / Explorer) to save all finals in **one folder**. Temporary files, caches and failed renders are cleaned up silently afterwards.

## Capabilities in detail

| Area | What you get |
|---|---|
| Framing | Face-tracking 9:16 reframe (OpenCV + MediaPipe), centred speaker, camera-cut detection, multi-person shots with active-speaker detection by mouth movement |
| Cut boundaries | Start/end decided from the **audio energy** of the source (Whisper word times are imprecise at the edges); a border check rejects clips that start mid-word or end on a voice |
| Captions | 4 styles that fit the safe zone: `editorial-highlight`, `retro-typer`, `rolodex-flip`, `smoke-exit`; word-by-word, synced to the voice attack; highlight colour follows the palette |
| Palettes | 15 curated presets or your own hex colours, with an automatic aesthetic check (contrast, colour distance, colour-blind safety) |
| Highlight words | 4 fonts (Anton, Archivo Black, Alfa Slab One, DM Serif Display); each word 30–55 % covered by the speaker, worst letter ≥ 30 % visible, otherwise dropped, never shipped unreadable; minimum 5 per clip |
| Safe zones | Universal profile by default plus per-network profiles in `regras.json`; verified by measurement, not by eye |
| Resolution | Always 1080×1920 out; if a crop needs upscaling the report shows the factor and says it is not native resolution |
| Review | Line-by-line screen, per-clip approval, glossary per client |
| Examples | 576 real GIF previews (style × palette × font) so every option shows what it will look like |
| Workspace hygiene | Raw video via symlink (never duplicated), temp work in the tool folder, one output folder, silent cleanup after saving |
| Cost | Zero: local models, no API keys, no credits. Scoring and grammar use your own Claude CLI plan |

## Self-evolution and requirements checking

`iniciar.py` runs on every start:
1. Reminds the AI to activate the **`ponytail`** skill before anything else.
2. **Checks and installs** Python libs (own `.venv`), FFmpeg, Node 18+, the caption engine (puppeteer-core), Whisper + model, yt-dlp, Chrome/Edge/Chromium and RobustVideoMatting. A missing mandatory item is announced in the terminal and as a banner in the UI.
3. **Checks, downloads and links the mandatory skills** (`ponytail`, `virality`, `hook-writer`, `captions-and-clipping`, `ig-virais`, and `CineLabs-Cortes` itself) into every AI skills folder it finds (`~/.claude/skills`, `~/.codex/skills`, `~/.agents/skills`). The list lives in [`skills.json`](skills.json).
4. **Updates** skills, RobustVideoMatting, Python libraries and yt-dlp from their GitHub / package sources, and this repository itself when installed with `git clone`. If an update breaks the libraries it rolls back.
5. Starts the server and **opens the interface**.

Flags: `--verificar` (check only), `--sem-atualizar` (skip updates), `--sem-abrir` (don't open the browser).

## Use it from an AI agent

The skill name is **CineLabs-Cortes**. Ask your agent: *"use the CineLabs-Cortes skill to cut this video"*. `SKILL.md` makes the agent activate `ponytail` first, run `iniciar.py`, and then follow the pipeline (preflight, briefing questions, scoring, review, render). The code **refuses** to process without the preflight and to render without approved captions.

## Requirements the installer cannot satisfy for you
- **Claude CLI**, logged in ([claude.com/claude-code](https://claude.com/claude-code)): used for viral scoring and grammar review.
- **macOS:** Homebrew. **Windows:** winget. **Linux:** install ffmpeg, node, whisper.cpp and yt-dlp with your package manager (needs sudo).
- Disk: ~1.1 GB for the Python environment, ~470 MB for the Whisper model, plus the video work area.
- Apple Silicon (MPS) is used for the person cut-out when available; otherwise it runs on CPU (slower).

## Limitations
- **Portuguese (Brazil) only for now:** Whisper runs with `-l pt`, and the scoring/grammar prompts and the UI are in Portuguese. Other languages need code changes.
- **Tested end to end on macOS only.** Windows and Linux install paths exist in the code but were not run.
- Viral score is a reasoned estimate, not a measured prediction.
- Active-speaker detection has no ground-truth validation.

## Licenses and credits
Caption engine `captions` by Vibha Ramprakash (MIT, see `motor-legendas/LICENSE`). [RobustVideoMatting](https://github.com/PeterL1n/RobustVideoMatting) (GPL-3.0) is cloned at install time and not included here. Third-party skills are downloaded from their original repositories under their own licenses. This repository has no license file yet: all rights reserved by the author until one is added.
