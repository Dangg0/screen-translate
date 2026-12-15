<img src="logo.png" alt="Screen Translate logo" width="96" align="right">

# Screen Translate

Live English subtitles for Chinese videos, games and web pages on Windows. Draw a box over Chinese text on your screen, and the English appears in a small window you can place anywhere, even on top of a full-screen video.

Built for Chinese dramas on YouTube with subtitles burned into the picture, where the browser's translate button can't help.

- **Private and free.** Reading and translating both happen on your own computer. The app sends nothing you watch anywhere, and there are no accounts, keys or limits.
- **Fast.** About a quarter of a second from subtitle to English on a laptop graphics card.
- **Learns.** Correct a line with **Fix** and it stays corrected. Teach it character names and story words so they come out the same every time.

> **A personal project.** I made this for my own use, mainly watching Chinese dramas on YouTube. I'm sharing it in case it helps others, but it comes as it is, with no promises or support. Whether you use it is up to you.

> **Made and taught with AI.** The app was written with Claude, Anthropic's AI assistant, and I use Claude to teach it better translations. The translating itself is done by an AI model too. See [How AI is used](#how-ai-is-used).

> **Works offline, but needs a capable computer.** Once installed, it needs no internet at all. Translating runs entirely on your computer, though, so it needs a reasonably modern processor, enough memory, and ideally a graphics card. See [Requirements](#requirements) and [What has been tested](#what-has-been-tested).

## Requirements

- Windows 10 (version 2004 or later) or Windows 11
- 64-bit [Python 3.12](https://www.python.org/downloads/) (exactly 3.12: the text reader doesn't support newer versions yet; other versions can stay installed alongside)
- About 2 GB of disk space, plus about 1.4 GB downloaded during installation
- 16 GB of memory (RAM), as tested; less may work but hasn't been tried
- A graphics card is strongly recommended. The translator uses about 1.6–1.9 GB of graphics memory, so a card with 4 GB, like the one tested, is a comfortable fit. Without a graphics card it runs on the processor; this hasn't been tested and will be noticeably slower.

## Install

1. Download this project: **Code → Download ZIP**, then unzip it into a folder of your own, for example `Documents\ScreenTranslate`.
2. Open that folder, right-click an empty space, choose **Open in Terminal**, and run:

   ```powershell
   powershell -ExecutionPolicy Bypass -File install.ps1
   ```

   The installer downloads the translation engine ([llama.cpp](https://github.com/ggml-org/llama.cpp)) and model ([Tencent Hy-MT3 1.8B](https://huggingface.co/tencent/Hy-MT3-1.8B-GGUF)), about 1.4 GB, from their official sources. It checks each file's checksum before using it, and puts a shortcut on your desktop.

## Use

1. Start **Screen Translate** from the desktop shortcut. The screen dims.
2. Drag a box tightly around where the subtitles appear. Leave out channel names and moving graphics.
3. The English appears in the dark window, in white with an outline like real subtitles. Drag anywhere on it to move it, and drag any edge or corner to resize it; the text grows and shrinks to fit.

The window has no title bar. Its buttons appear while the mouse is over it:

- **Choose area** draws a new box. Draw it again after scrolling, resizing the video or switching to full screen.
- **Pause** stops reading the screen.
- **Fix** corrects the line on screen. Type better English and the app remembers it.
- **✕** closes the app. It also has a taskbar button.

The first line after starting can take a few seconds while the translator loads.

## Teaching it

The app keeps two files in its folder. Neither is uploaded anywhere.

- **`memory.json`** holds what it has learned. Open it in Notepad and add to it; changes apply straight away, with no restart.
  - `terms` are names and words that must always translate the same way: `"林逸": "Lin Yi"`, `"丧尸": "zombie"`.
  - `lines` are whole subtitles with their correct English. That subtitle always gets this English, and similar subtitles are shown it as an example.

  ```json
  {
   "terms": {"林逸": "Lin Yi", "二阶": "tier-2"},
   "lines": {"爱说不说": "Take it or leave it."}
  }
  ```

- **`history.jsonl`** lists every subtitle the app translated and the English it gave. It's there so you can find mistakes, or ask an AI assistant to review it and suggest additions to `memory.json`. It records everything you watch, so delete it whenever you like.

## What has been tested

Only on one laptop, by one person, so far. Treat these numbers as a guide, not a promise.

**The laptop**

| Part | Spec |
|---|---|
| Processor | Intel Core i7-11800H (8 cores) |
| Memory | 16 GB |
| Graphics | NVIDIA GeForce RTX 3050 Ti Laptop GPU, 4 GB, plus Intel UHD built-in graphics |
| System | Windows 11 Pro, Python 3.12 |
| Screens | Laptop screen 1920×1080, plus a second monitor at 1600×900 |

**What it was used for**

Chinese dramas and short dramas on YouTube, in the Vivaldi browser on the second monitor, with Chinese subtitles burned into the picture. These were mostly modern and post-apocalyptic survival stories, with game-style terms, character names and casual speech. It was tested in the normal YouTube view and in full screen.

**Speed and load**

- Reading the subtitle: about 0.1 seconds.
- Translating it: about 0.1–0.3 seconds. The first line after starting takes a few seconds while the translator loads.
- Processor: about 8% while watching.
- Graphics memory: about 1.6–1.9 GB.

**Accuracy**

- **Reading the Chinese** was near-perfect on clear subtitles: across several hundred subtitles, only a handful had one wrong character. Moving graphics and signs are sometimes misread, so a tight box helps.
- **The English** was understandable for most lines. On its own, about one line in eight still came out wrong in meaning, mostly short slang, jokes, and lines that depend on the previous scene. For example, 当牛马都行 ("We'll work like dogs") came out as "Works for both oxen and horses".
- **Teaching it helps.** After adding character names and story words to `memory.json`, they came out the same every time. Corrected lines always come out right, and similar lines often improve too.

**Not tested yet:** computers without a graphics card, AMD or Intel Arc graphics cards, Windows 10, websites other than YouTube, and paid streaming services (some block screen capture).

## How AI is used

To be open about it, AI is involved in three ways.

1. **Building it.** The app, the installer and this README were written by Claude (Anthropic's AI assistant, in Claude Code), following my requests and feedback. Claude also tested it on my laptop and measured the speed and accuracy figures above, while I watched and tried it out. I decided what it should do and tried each version, but the code itself was written by AI.
2. **Translating.** The English comes from Tencent's Hy-MT3 translation model, an AI model that runs on your own computer. Like any machine translation, it makes mistakes and can sound confident when it's wrong.
3. **Teaching it.** After watching, I ask Claude to read `history.jsonl`, find wrong or inconsistent translations, and add names, terms and corrected lines to `memory.json`. Most of the corrections in my own memory file came from Claude, not from me.

**What this means for privacy.** The app itself never goes online. But when I ask Claude to review my history, the subtitles in that history are sent to Anthropic, because Claude runs online. Reviews are optional and up to you: you can teach the app by hand, ask any AI assistant you trust, or not teach it at all. My own `memory.json` and `history.jsonl` are not included in this project.

## Limits

- Chinese to English only, and Windows only.
- It reads text, not speech. Videos need visible Chinese subtitles.
- Each subtitle is translated on its own, so slang, jokes and lines that depend on the previous scene can come out wrong. Teaching it names and terms helps a lot; it is still a small model and not a human translator.
- Some streaming services block screen capture, so their videos come through black.
- If you force-quit the app from Task Manager, also end `llama-server.exe`, or it keeps using graphics memory.

## How it works

`screen_translate.py` is the whole app.

1. It captures the box about four times a second.
2. [RapidOCR](https://github.com/RapidAI/RapidOCR) reads the Chinese.
3. When the text changes, it goes to Tencent's Hy-MT3 1.8B translation model, run by llama.cpp's server on your graphics card. That server listens only on this computer and only accepts requests carrying a password the app makes fresh each time it starts.
4. The app's own window is hidden from screen capture, so it never reads its own English.

Self-check: `.venv\Scripts\python screen_translate.py --test`

## Credits and licences

This project is MIT licensed (see `LICENSE`). The installer downloads these separately, under their own licences:

- Tencent Hy-MT3 1.8B, Apache 2.0
- llama.cpp, MIT
- RapidOCR and its PaddleOCR models, Apache 2.0, plus ONNX Runtime (MIT), NumPy (BSD) and Pillow (MIT-CMU), from PyPI
