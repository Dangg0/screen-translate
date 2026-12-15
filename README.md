# Screen Translate

Live English subtitles for Chinese videos, games and web pages on Windows. Draw a box over Chinese text on your screen, and the English appears in a small window you can place anywhere, even on top of a full-screen video.

Built for Chinese dramas on YouTube with subtitles burned into the picture, where the browser's translate button can't help.

- **Private and free.** Reading and translating both happen on your own computer. Nothing you watch is sent anywhere, and there are no accounts, keys or limits.
- **Fast.** About a quarter of a second from subtitle to English on a laptop graphics card.
- **Learns.** Correct a line with **Fix** and it stays corrected. Teach it character names and story words so they come out the same every time.

## Requirements

- Windows 10 (version 2004 or later) or Windows 11
- 64-bit [Python 3.12](https://www.python.org/downloads/) (exactly 3.12: the text reader doesn't support newer versions yet; other versions can stay installed alongside)
- About 2 GB of disk space
- A graphics card with at least 2 GB of memory is recommended. Without one, it runs on the processor and is slower.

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
3. The English appears in the black window. Drag its edges to resize it; the text grows and shrinks to fit.

The window's buttons:

- **Choose area** draws a new box. Draw it again after scrolling, resizing the video or switching to full screen.
- **Pause** stops reading the screen.
- **Fix** corrects the line on screen. Type better English and the app remembers it.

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
