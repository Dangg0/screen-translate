"""Draw a box over Chinese subtitles; the English shows in a small window on top.

Run the self-check with: .venv\\Scripts\\python screen_translate.py --test
memory.json holds names, terms and corrected lines; history.jsonl records what was translated.
"""
import atexit
import ctypes
import datetime
import difflib
import functools
import json
import os
import queue
import re
import secrets
import socket
import subprocess
import sys
import threading
import time
import tempfile
import tkinter as tk
from tkinter import simpledialog
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageGrab
from rapidocr_onnxruntime import RapidOCR

CHINESE = re.compile(r"[\u3400-\u9fff]")
FOLDER = Path(__file__).resolve().parent
HISTORY = FOLDER / "history.jsonl"
HYMT = FOLDER / "hymt"  # Tencent Hy-MT3 1.8B and llama.cpp, both run offline
BACKGROUND = "#141414"  # the window: near-black, softer than pure black around the outlined text
INTERVAL = 0.15  # seconds between looks; some subtitles last only 0.3 s
# Longer text overflows the translator, which then answers with one of the examples, so it goes in pieces.
PIECE = 300  # characters

PROMPT = "将以下文本翻译为英语，注意只需要输出翻译后的结果，不要额外解释：\n\n"
# Shown to the translator as earlier work: casual lines, and phrases run together without punctuation.
EXAMPLES = (
    ("快走这里不能待了", "Let's go, we can't stay here."),
    ("他都去了半个钟头了", "He's been gone for half an hour."),
    ("信不信由你", "Believe it or not, up to you."),
    ("还差二十块", "Still twenty short."),
    ("一把刀换两瓶水", "One knife for two bottles of water."),
    ("怕什么有我在没人敢动你", "Don't be scared. I'm here, nobody will dare touch you."),
    ("这下够升3级了", "That's enough to upgrade three times."),
    ("丧尸来了快关门", "Zombies are coming, shut the door!"),
    ("他嘴角微微上扬", "The corner of his mouth curled up slightly."),
)


def make_reader():
    # -1: always locate the text first; the default treats a wide strip as one long line.
    # max 1500: the default enlarges a thin strip to a huge image and takes 2 s instead of 0.1 s.
    # 2 threads: measured faster than using every core, with a fifth of the processor load.
    # 0.8: on real videos subtitles scored 0.85 and up, misread signs and moving graphics mostly lower.
    return RapidOCR(width_height_ratio=-1, det_limit_type="max", det_limit_side_len=1500, intra_op_num_threads=2,
                    text_score=0.8)


def read_chinese(reader, image):
    found, _ = reader(np.array(image.convert("RGB"))[:, :, ::-1])
    # shortcut: each screen line is translated alone, join wrapped lines if used for long paragraphs
    return "\n".join(text for _, text, _ in found or [] if CHINESE.search(text))


class Memory:
    """Names, terms and corrected lines, kept in a JSON file that anyone can edit."""

    def __init__(self, path):
        self.path, self.stamp, self.terms, self.lines = path, None, {}, {}
        self.problem = None  # why the file on disk could not be loaded, if it couldn't

    def refresh(self):
        """Reload when the file changed on disk; True if it did. A broken file keeps the last good copy."""
        stamp = self.path.stat().st_mtime_ns if self.path.exists() else None
        if stamp == self.stamp:
            return False
        self.stamp = stamp  # a broken file is reported once, not retried on every subtitle
        try:
            # utf-8-sig: Notepad can save with an invisible byte-order mark at the start.
            saved = json.loads(self.path.read_text(encoding="utf-8-sig")) if stamp else {}
            terms, lines = saved.get("terms", {}), saved.get("lines", {})
            if not (isinstance(terms, dict) and isinstance(lines, dict)):
                raise ValueError('"terms" and "lines" must each be a list in { }')
        except (ValueError, AttributeError) as error:  # bad JSON, bad text encoding, or the wrong shape
            self.problem = f"{self.path.name} has a mistake ({error}). Using the last good copy until it's fixed."
            return False
        self.terms, self.lines, self.problem = terms, lines, None
        return True

    def save_line(self, chinese, english):
        self.refresh()
        if self.problem:  # saving now would overwrite the person's unfinished edits
            raise ValueError(self.problem)
        # A new dict, not a change to the old one, which the translating thread may be reading right now.
        self.lines = {**self.lines, chinese: english}
        temporary = self.path.with_suffix(".tmp")  # written whole, then swapped in, so a crash can't half-write it
        temporary.write_text(json.dumps({"terms": self.terms, "lines": self.lines}, ensure_ascii=False, indent=1),
                             encoding="utf-8")
        os.replace(temporary, self.path)

    def similar(self, text, count=3):
        """Corrected lines that look like this one, to show the translator as worked examples."""
        scored = [(difflib.SequenceMatcher(None, text, chinese).ratio(), chinese) for chinese in self.lines]
        return [(c, self.lines[c]) for score, c in sorted(scored, reverse=True)[:count] if score >= 0.5]


memory = Memory(FOLDER / "memory.json")


class Translator:
    """Runs the translation model in a hidden helper program that only this laptop can reach."""

    process = None

    def start(self):
        if self.process and self.process.poll() is None:
            return
        server = str(HYMT / "engine" / "llama-server.exe")
        hidden = subprocess.CREATE_NO_WINDOW
        with socket.socket() as probe:  # let Windows pick a free port
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        self.url = f"http://127.0.0.1:{port}"
        # A fresh key each run: web pages open in a browser could otherwise send it requests.
        self.key = secrets.token_urlsafe(24)
        command = [server, "-m", str(HYMT / "model.gguf"), "--host", "127.0.0.1", "--port", str(port),
                   "--api-key", self.key, "--no-webui", "-ngl", "99", "-c", "4096", "-np", "1", "-t", "2"]
        # Left alone it would share the work with slower built-in graphics, so pick a graphics card if there is one.
        # NVIDIA first: on Ryzen laptops the built-in "AMD Radeon(TM) Graphics" is listed before the NVIDIA card.
        devices = subprocess.run([server, "--list-devices"], capture_output=True, text=True, creationflags=hidden)
        listing = devices.stdout + devices.stderr
        card = re.search(r"(\w+): NVIDIA", listing) or re.search(r"(\w+): (?:AMD|Radeon)", listing)
        if card:
            command += ["--device", card[1]]
        self.process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                        stderr=subprocess.DEVNULL, creationflags=hidden)
        # shortcut: a force-killed app leaves the helper running, use a Windows job object if that happens
        atexit.register(self.process.terminate)
        deadline = time.time() + 120
        while time.time() < deadline:
            if self.process.poll() is not None:
                raise RuntimeError("the translator could not start")
            try:
                urllib.request.urlopen(self.url + "/health", timeout=2).close()
                return
            except OSError:  # still loading
                time.sleep(0.3)
        self.process.terminate()
        raise RuntimeError("the translator took too long to start")

    def translate(self, text):
        if memory.refresh():
            self.remembered.cache_clear()
        return self.remembered(text)

    @functools.lru_cache(maxsize=500)
    def remembered(self, text):
        known = [memory.lines.get(line) for line in text.split("\n")]
        if text in memory.lines or all(known):
            return memory.lines.get(text) or "\n".join(known)
        lines = text.split("\n")
        if len(text) > PIECE and len(lines) > 1:  # whole lines per piece, so no sentence is cut in two
            pieces, piece = [], []
            for line in lines:
                if piece and len("\n".join(piece + [line])) > PIECE:
                    pieces.append(piece)
                    piece = []
                piece.append(line)
            return "\n".join(self.remembered("\n".join(piece)) for piece in pieces + [piece])
        self.start()
        messages = []
        for chinese, english in EXAMPLES + tuple(memory.similar(text)):
            messages += [{"role": "user", "content": PROMPT + chinese}, {"role": "assistant", "content": english}]
        terms = [f"{chinese} 翻译成 {english}" for chinese, english in memory.terms.items() if chinese in text]
        # The translator's own format for required terms.
        hint = "参考下面的翻译：\n" + "\n".join(terms) + "\n" if terms else ""
        messages.append({"role": "user", "content": hint + PROMPT + text})
        body = json.dumps({"messages": messages,
                           "temperature": 0, "repeat_penalty": 1.05, "max_tokens": 400}).encode()
        request = urllib.request.Request(self.url + "/v1/chat/completions", body, {"Content-Type": "application/json",
                                                                         "Authorization": "Bearer " + self.key})
        with urllib.request.urlopen(request, timeout=30) as reply:
            return json.load(reply)["choices"][0]["message"]["content"].strip()


translator = Translator()


class App:
    def __init__(self):
        self.box = None
        self.paused = False
        self.shown = None  # (Chinese, English) on screen now
        self.messages = queue.Queue()

        self.root = root = tk.Tk()
        root.title("Screen Translate")
        root.iconbitmap(default=str(FOLDER / "logo.ico"))  # default: the Fix and Choose area windows get it too
        root.attributes("-topmost", True)
        root.geometry(f"900x170+{(root.winfo_screenwidth() - 900) // 2}+40")
        root.minsize(250, 90)

        self.text, self.redraw = "Starting...", None
        self.canvas = tk.Canvas(root, bg=BACKGROUND, highlightthickness=0, cursor="fleur")
        self.canvas.pack(expand=True, fill="both")
        self.canvas.bind("<Configure>", self.draw_soon)
        # Drag anywhere to move. Not by handing the drag to Windows: its move loop runs Tk timers mid-call and crashes Python.
        self.canvas.bind("<ButtonPress-1>", lambda e: setattr(self, "held", (e.x_root - root.winfo_x(), e.y_root - root.winfo_y())))
        self.canvas.bind("<B1-Motion>", lambda e: root.geometry(f"+{e.x_root - self.held[0]}+{e.y_root - self.held[1]}"))

        # Buttons float over the bottom of the text and show only while the mouse is over the window.
        self.bar = bar = tk.Frame(root, bg=BACKGROUND)
        dark = dict(bg="#262626", fg="#e5e5e5", activebackground="#3d3d3d", activeforeground="white",
                    relief="flat", bd=0, padx=12, pady=3, font=("Segoe UI", 10), cursor="hand2")
        tk.Button(bar, text="Choose area", command=self.choose, **dark).pack(side="left", padx=(6, 4), pady=6)
        self.pause_button = tk.Button(bar, text="Pause", command=self.toggle, **dark)
        self.pause_button.pack(side="left", pady=6)
        tk.Button(bar, text="Fix", command=self.fix, **dark).pack(side="left", padx=4, pady=6)
        tk.Button(bar, text="\u2715", command=root.destroy, **dark).pack(side="right", padx=4, pady=6)

        root.update()
        user32 = ctypes.windll.user32
        window = user32.GetParent(root.winfo_id())
        # No title bar, but keep the sizing border: Windows itself then resizes it smoothly from any edge.
        style = user32.GetWindowLongW(window, -16)
        user32.SetWindowLongW(window, -16, style & ~0x00C00000)  # remove WS_CAPTION
        user32.SetWindowPos(window, 0, 0, 0, 0, 0, 0x27)  # frame changed; same place, size and order
        # Hide this window from screen capture so it never reads its own text (Windows 10 2004+).
        user32.SetWindowDisplayAffinity(window, 0x11)
        # Windows 11: rounded corners, and border and top edge in the window's colour instead of the accent colour.
        for setting, value in ((33, 2), (34, 0x3a3a3a), (35, 0x141414)):  # colours are 0x00BBGGRR
            ctypes.windll.dwmapi.DwmSetWindowAttribute(window, setting, ctypes.byref(ctypes.c_int(value)), 4)

        threading.Thread(target=self.work, daemon=True).start()
        self.show()
        self.choose()

    def show(self):
        while not self.messages.empty():
            self.text = self.messages.get()
            self.draw()
        x, y = self.root.winfo_pointerxy()
        over = self.root.winfo_containing(x, y) is not None or self.root.grab_current() is not None
        if over and not self.bar.winfo_ismapped():
            self.bar.place(relx=0, rely=1, relwidth=1, anchor="sw")
        elif not over and self.bar.winfo_ismapped():
            self.bar.place_forget()
        self.root.after(100, self.show)

    def draw_soon(self, event=None):
        """Redraw once the size settles, not on every step of a resize."""
        if self.redraw:
            self.root.after_cancel(self.redraw)
        self.redraw = self.root.after(30, self.draw)

    def draw(self):
        """Subtitle-style text: white with a dark outline, sized to the window, smaller only when a long line needs the room."""
        canvas = self.canvas
        canvas.delete("all")
        width, height = canvas.winfo_width(), canvas.winfo_height()
        middle = (width / 2, height / 2)
        # At most a quarter of the height: short lines stay on one line, clear of the buttons when they show.
        for size in range(max(12, min(90, height // 4)), 11, -2):
            font = ("Segoe UI Semibold", -size)  # negative: pixels
            text = canvas.create_text(*middle, text=self.text, font=font, width=width - 20, justify="center")
            left, top, right, bottom = canvas.bbox(text)
            if bottom - top <= height - 8 and right - left <= width - 8 or size <= 13:
                break
            canvas.delete(text)
        edge = max(1, size // 16)
        for dx in (-edge, 0, edge):
            for dy in (-edge, 0, edge):
                if dx or dy:
                    canvas.create_text(middle[0] + dx, middle[1] + dy, text=self.text, font=font,
                                       width=width - 20, justify="center", fill="black")
        canvas.itemconfig(text, fill="white")
        canvas.tag_raise(text)
        if memory.problem:
            canvas.create_text(8, 6, anchor="nw", text="memory.json has a mistake", fill="#fbbf24",
                               font=("Segoe UI", 9))

    def toggle(self):
        self.paused = not self.paused
        self.pause_button.config(text="Resume" if self.paused else "Pause")

    def fix(self):
        """Correct the line on screen; the memory keeps it for next time."""
        if not self.shown:
            self.messages.put("Nothing to fix yet. Press Fix while a translation is showing.")
            return
        chinese, english = self.shown
        was_paused, self.paused = self.paused, True  # hold the line still while typing
        better = simpledialog.askstring(
            "Fix translation", f"Chinese:  {chinese}\nApp's English:  {english}\n\nCorrect English:",
            initialvalue=english, parent=self.root)
        self.paused = was_paused
        if better and better.strip() and better.strip() != english:
            try:
                memory.save_line(chinese, better.strip())
            except ValueError as error:
                self.messages.put(f"Not saved: {error}")
                return
            self.shown = (chinese, better.strip())
            self.messages.put(better.strip())

    def choose(self):
        """Dim every screen and let the user drag a box."""
        self.box = None
        left, top, width, height = (ctypes.windll.user32.GetSystemMetrics(n) for n in (76, 77, 78, 79))
        cover = tk.Toplevel(self.root, bg="black", cursor="crosshair")
        cover.overrideredirect(True)
        cover.geometry(f"{width}x{height}+{left}+{top}")
        cover.attributes("-alpha", 0.35, "-topmost", True)
        canvas = tk.Canvas(cover, bg="black", highlightthickness=0)
        canvas.pack(fill="both", expand=True)
        outline = canvas.create_rectangle(0, 0, 0, 0, outline="yellow", width=3)
        start = []

        def press(e):
            start[:] = [e.x, e.y]

        def drag(e):
            if start:
                canvas.coords(outline, *start, e.x, e.y)

        def release(e):
            if not start:
                return
            x1, x2 = sorted((start[0], e.x))
            y1, y2 = sorted((start[1], e.y))
            cover.destroy()
            if x2 - x1 < 20 or y2 - y1 < 15:
                self.messages.put("That box was too small. Press Choose area and drag again.")
                return
            self.box = (left + x1, top + y1, left + x2, top + y2)
            self.messages.put("Watching for Chinese text...")

        def cancel(_):
            cover.destroy()
            self.messages.put("Press Choose area, then drag a box over the Chinese text.")

        canvas.bind("<ButtonPress-1>", press)
        canvas.bind("<B1-Motion>", drag)
        canvas.bind("<ButtonRelease-1>", release)
        cover.bind("<Escape>", cancel)
        cover.focus_force()
        self.messages.put("Drag a box over the Chinese text. Esc cancels.")

    def work(self):
        reader, last_box, last_text = None, None, ""
        while True:
            time.sleep(INTERVAL)
            try:
                if reader is None:  # load while the box is being drawn
                    translator.translate("你好")  # the first request is slow, so spend it here
                    reader = make_reader()
                box = self.box
                if box is None or self.paused:
                    continue
                text = read_chinese(reader, ImageGrab.grab(box, all_screens=True))
                # With no new Chinese, the last translation stays up so it can be finished.
                if not text or (text, box) == (last_text, last_box):
                    continue
                english = translator.translate(text)
                if box == self.box:
                    self.messages.put(english)
                    self.shown = (text, english)
                try:
                    with HISTORY.open("a", encoding="utf-8") as history:
                        when = datetime.datetime.now().isoformat(timespec="seconds")
                        history.write(json.dumps({"time": when, "chinese": text, "english": english},
                                                 ensure_ascii=False) + "\n")
                except OSError:  # e.g. open in Excel, which locks it; the history is optional, the translation is not
                    pass
                last_text, last_box = text, box
            except Exception as error:  # keep watching: one bad look must not end the session
                self.messages.put(f"Problem, retrying: {error}")
                time.sleep(3)


def self_check():
    reader = make_reader()
    font = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 40)
    for line in ("你怎么现在才来", "我等了你三年"):
        image = Image.new("RGB", (1400, 110), (90, 120, 100))
        ImageDraw.Draw(image).text((500, 25), line, font=font, fill="white", stroke_width=3, stroke_fill="black")
        started = time.time()
        assert read_chinese(reader, image) == line
        print(f"read in {time.time() - started:.2f}s:", translator.translate(line))
    blank = Image.new("RGB", (1400, 110))
    ImageDraw.Draw(blank).text((500, 25), "English only", font=font, fill="white")
    assert read_chinese(reader, blank) == ""
    assert "Lin Yi" in translator.translate("恭喜玩家林逸")
    paragraph = "我们来到了一座废弃的城市，街道上到处都是丧尸。为了活下去，我们必须在天黑之前找到食物和水。"
    page = translator.translate("\n".join(paragraph + str(n) for n in range(30)))  # about one screen of article
    assert page.lower().count("zombie") >= 25 and "half an hour" not in page, "long text must not overflow"

    global memory  # a scratch memory, so the self-check never touches the real one
    memory = Memory(Path(tempfile.mkdtemp()) / "memory.json")
    reading = iter(memory.lines)  # as the translating thread might be, while Fix saves
    memory.save_line("这女的我要定了", "This woman is mine, I've decided.")
    list(reading)  # would raise "dictionary changed size during iteration" if saving changed the dict in place
    assert translator.translate("这女的我要定了") == "This woman is mine, I've decided."
    assert translator.translate("这女的我要定了\n这女的我要定了").count("mine") == 2
    print("similar line:", translator.translate("这辆车我要定了"))
    saved = json.loads(memory.path.read_text(encoding="utf-8"))
    saved["terms"]["青浅"] = "Azure"
    memory.path.write_text(json.dumps(saved, ensure_ascii=False), encoding="utf-8")
    assert "Azure" in translator.translate("青浅修一下"), "a term added to the file is used without restarting"

    good = memory.path.read_text(encoding="utf-8")
    memory.path.write_text(good.replace('"Azure"', '"Azure",,'), encoding="utf-8")  # a typo while editing
    assert "Azure" in translator.translate("青浅修一下好吗"), "a broken file keeps the last good memory"
    assert memory.problem and "memory.json" in memory.problem
    try:
        memory.save_line("好渴啊", "So thirsty.")
        raise AssertionError("Fix must not overwrite a file that is being edited")
    except ValueError:
        assert ",," in memory.path.read_text(encoding="utf-8")
    memory.path.write_bytes(b"\xef\xbb\xbf" + good.replace("Azure", "Teal").encode())  # Notepad's byte-order mark
    assert "Teal" in translator.translate("青浅修一下好吗") and not memory.problem
    print("OK")


if __name__ == "__main__":
    ctypes.windll.shcore.SetProcessDpiAwareness(2)  # real pixels, so the drawn box matches the capture
    # Its own taskbar button and icon, instead of being grouped under Python's.
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("ScreenTranslate")
    if "--test" in sys.argv:
        self_check()
    else:
        App().root.mainloop()
