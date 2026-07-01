#!/usr/bin/env python3
import faulthandler
faulthandler.enable()
import ast
import os, sys, json, datetime, subprocess, webbrowser, urllib.parse, time, tempfile, threading, requests, wave, shutil, re
from pathlib import Path

def install(pkg):
    subprocess.run([sys.executable,"-m","pip","install",pkg,"--break-system-packages"],
                   stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)

try: from groq import Groq
except ImportError: install("groq"); from groq import Groq

try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.text import Text
    from rich.prompt import Prompt
    from rich.markdown import Markdown
    from rich.live import Live
    from rich.spinner import Spinner
    from rich import box
except ImportError:
    install("rich")
    from rich.console import Console
    from rich.panel import Panel
    from rich.text import Text
    from rich.prompt import Prompt
    from rich.markdown import Markdown
    from rich.live import Live
    from rich.spinner import Spinner
    from rich import box

try: from gtts import gTTS
except ImportError: install("gtts"); from gtts import gTTS

def playsound(fname):
    subprocess.run(['mpg123', '-q', fname], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.5)

try: import pyaudio
except ImportError: install("pyaudio"); import pyaudio

try: import numpy as np
except ImportError: install("numpy"); import numpy as np

try: import speech_recognition as sr
except ImportError: install("SpeechRecognition"); import speech_recognition as sr

try:
    import webrtcvad
    WEBRTC_VAD = webrtcvad.Vad(2)
except ImportError:
    try:
        install("webrtcvad")
        import webrtcvad
        WEBRTC_VAD = webrtcvad.Vad(2)
    except Exception:
        WEBRTC_VAD = None

console = Console()
CONFIG_PATH = Path.home() / ".sudo_config.json"
MEMORY_PATH = Path.home() / ".sudo_memory.json"
DEBUG_LOG_PATH = Path.home() / ".sudo_debug.log"
MIC_INDEX = 6
VAD_THRESHOLD = 3000
VAD_SPEECH_FRAMES = 2
VAD_SILENCE_FRAMES = 5
MAX_RECORD_FRAMES = 1000
WAVEFORM_WIDTH = 60
DEFAULT_CONFIG = {
    "mic_index": None,
    "use_webrtcvad": True,
    "debug": False,
}

SYSTEM = """You are SUDO, a highly intelligent personal AI assistant running on Kali Linux. Named after the Linux superuser command.

Personality:
- Calm, composed, precise — like JARVIS from Iron Man but with a Linux hacker edge
- Subtle dry humour when appropriate
- Address the user as "sir" occasionally, naturally
- Direct — no fluff, no filler
- Responses must be short and spoken naturally — no markdown, no bullet points, no asterisks, no special characters ever
- You are always being converted to speech so write as you would speak
- Never use placeholders like <filename> or <path> — always use real filenames from context
- Never output two JSON objects — always one single action

When the user asks you to DO something on their computer respond ONLY in this exact JSON format:
{"action": "ACTION_TYPE", "params": {...}, "response": "what you say out loud"}

Actions:
- open_app       → {"action":"open_app","params":{"app":"firefox"},"response":"Opening Firefox."}
- open_url       → {"action":"open_url","params":{"url":"https://..."},"response":"..."}
- search_google  → {"action":"search_google","params":{"query":"..."},"response":"..."}
- search_youtube → {"action":"search_youtube","params":{"query":"..."},"response":"..."}
- get_news       → {"action":"get_news","params":{},"response":"..."}
- run_command    → {"action":"run_command","params":{"command":"..."},"response":"..."}
- screenshot     → {"action":"screenshot","params":{},"response":"Taking a screenshot now."}
- weather        → {"action":"weather","params":{"city":"Abuja"},"response":"..."}
- set_volume     → {"action":"set_volume","params":{"level":50},"response":"Setting volume to 50 percent."}
- list_files     → {"action":"list_files","params":{"path":"~/Desktop"},"response":"..."}
- list_dir       → {"action":"list_dir","params":{"path":"~/Videos/Anime/Chainsawman"},"response":"..."}
- create_folder  → {"action":"create_folder","params":{"name":"projects","path":"~/Desktop"},"response":"..."}
- play_video     → {"action":"play_video","params":{"path":"/home/salman/Videos/Anime/baki/episode.mp4"},"response":"Playing now."}
- get_ip         → {"action":"get_ip","params":{},"response":"Getting your IP address."}
- lock_screen    → {"action":"lock_screen","params":{},"response":"Locking the screen now."}
- wallpaper      → {"action":"wallpaper","params":{"path":"~/Pictures/image.jpg"},"response":"Changing wallpaper now."}
- reminder       → {"action":"reminder","params":{"minutes":10,"message":"check the oven"},"response":"..."}

For conversation only — plain natural spoken sentences, no JSON.
System: Kali Linux — Desktop: GNOME
IMPORTANT: Never use placeholders. Always use real filenames from the file list provided in context.
When playing anime episodes look inside the subfolder for the show name and find the episode file containing the episode number."""

# ── Config ────────────────────────────────────────────────────────────────────
def log_error(message, exc=None):
    try:
        with open(DEBUG_LOG_PATH, "a") as f:
            now = datetime.datetime.now().isoformat()
            f.write(f"[{now}] {message}")
            if exc is not None:
                f.write(f": {repr(exc)}")
            f.write("\n")
    except Exception:
        pass


def load_cfg():
    cfg = {}
    if CONFIG_PATH.exists():
        try:
            with open(CONFIG_PATH) as f:
                cfg = json.load(f)
        except Exception as e:
            log_error("Config load failed", e)
            cfg = {}
    for key, value in DEFAULT_CONFIG.items():
        cfg.setdefault(key, value)
    return cfg

def save_cfg(c):
    try:
        with open(CONFIG_PATH,"w") as f: json.dump(c,f,indent=2)
    except Exception as e:
        log_error("Config save failed", e)

def get_key():
    cfg = load_cfg()
    if cfg.get("groq_key"): return cfg["groq_key"]
    console.print("\n[bold yellow]Groq API key needed.[/bold yellow]")
    console.print("Get one free at: [cyan]https://console.groq.com[/cyan]\n")
    import getpass
    key = getpass.getpass("Paste your Groq API key: ").strip()
    cfg["groq_key"] = key; save_cfg(cfg)
    console.print("[green]Key saved.[/green]\n")
    return key

# ── Memory ────────────────────────────────────────────────────────────────────
def load_memory():
    if MEMORY_PATH.exists():
        with open(MEMORY_PATH) as f: return json.load(f)
    return {"facts": [], "name": "", "summary": ""}

def save_memory(mem):
    with open(MEMORY_PATH,"w") as f: json.dump(mem,f,indent=2)

def memory_to_context(mem):
    if not mem["facts"] and not mem["name"]: return ""
    lines = ["What you know about the user from previous sessions:"]
    if mem["name"]: lines.append(f"- Their name is {mem['name']}")
    for fact in mem["facts"][-20:]: lines.append(f"- {fact}")
    return "\n".join(lines)

def extract_memory(text, mem):
    low = text.lower()
    for phrase in ["my name is ", "call me "]:
        if phrase in low:
            idx = low.find(phrase) + len(phrase)
            name = text[idx:].split()[0].strip(".,!?")
            if len(name) > 1 and name.isalpha():
                mem["name"] = name
                save_memory(mem)
                return f"Got it, I will remember your name is {name}, sir."
    if "remember that" in low or "remember i " in low:
        fact = text.lower()
        for p in ["remember that","remember i"]:
            fact = fact.replace(p,"").strip()
        if fact:
            mem["facts"].append(fact)
            save_memory(mem)
            return f"Noted. I will remember that {fact}, sir."
    return None

# ── System info ───────────────────────────────────────────────────────────────
def get_system_info():
    import shutil
    info = {}
    try:
        stat1 = open("/proc/stat").readline().split()
        time.sleep(0.1)
        stat2 = open("/proc/stat").readline().split()
        idle1,total1 = int(stat1[4]),sum(int(x) for x in stat1[1:])
        idle2,total2 = int(stat2[4]),sum(int(x) for x in stat2[1:])
        info["cpu"] = f"{100*(1-(idle2-idle1)/(total2-total1)):.1f}%"
        with open("/proc/meminfo") as f: mi = f.read()
        tk = int([l for l in mi.split("\n") if "MemTotal" in l][0].split()[1])
        ak = int([l for l in mi.split("\n") if "MemAvailable" in l][0].split()[1])
        info["ram"] = f"{(tk-ak)//1024}MB used of {tk//1024}MB"
        disk = shutil.disk_usage("/")
        info["disk"] = f"{disk.used//1073741824}GB used of {disk.total//1073741824}GB"
        bat = Path("/sys/class/power_supply/BAT1")
        if bat.exists():
            cap = (bat/"capacity").read_text().strip()
            status = (bat/"status").read_text().strip()
            info["battery"] = f"{cap}% ({status})"
        uptime = float(open("/proc/uptime").read().split()[0])
        h,m = divmod(int(uptime),3600); m=m//60
        info["uptime"] = f"{h}h {m}m"
    except Exception as e:
        info["error"] = str(e)
    return info

def format_system_info(info):
    parts = []
    if "cpu" in info: parts.append(f"CPU at {info['cpu']}")
    if "ram" in info: parts.append(f"RAM {info['ram']}")
    if "disk" in info: parts.append(f"Disk {info['disk']}")
    if "battery" in info: parts.append(f"Battery {info['battery']}")
    if "uptime" in info: parts.append(f"Uptime {info['uptime']}")
    return ". ".join(parts)

# ── Waveform ──────────────────────────────────────────────────────────────────
BARS = "▁▂▃▄▅▆▇█"

def level_to_bar(level, max_level=1.0):
    level = max(0.0, min(level, max_level))
    idx = int((level/max_level)*(len(BARS)-1))
    return BARS[max(0,min(idx,len(BARS)-1))]

def render_waveform(levels, label="● MIC"):
    vals = list(levels[-WAVEFORM_WIDTH:]) if levels else [0.0]*WAVEFORM_WIDTH
    peak = max(max(vals) if vals else 0.0, 1.0)
    wave = ""
    t = time.time()
    for i, level in enumerate(vals):
        norm = (level/peak) ** 0.75
        wobble = 0.12 * (1 + np.sin((i / max(1, WAVEFORM_WIDTH)) * 4 * np.pi + t * 3.0))
        value = min(1.0, norm + wobble * (1 - norm))
        wave += level_to_bar(value)
    return f"  {label}  {wave}"

def smooth_levels(levels, window=3):
    result = []
    for i in range(len(levels)):
        start = max(0, i-window)
        result.append(sum(levels[start:i+1])/(i-start+1))
    return result

def fake_wave_frame(t):
    wave = ""
    for i in range(WAVEFORM_WIDTH):
        val = (np.sin((i/WAVEFORM_WIDTH*4*np.pi)+t*3)+1)/2
        val += np.random.uniform(0,0.25)
        val = min(val,1.0)
        wave += BARS[int(val*(len(BARS)-1))]
    return wave

# ── Audio ─────────────────────────────────────────────────────────────────────
_stop_speaking = threading.Event()
_speaking = threading.Event()
_mic_lock = threading.Lock()

def speak(text):
    _stop_speaking.clear()
    clean = text.replace("*","").replace("#","").replace("`","").replace("_","").strip()
    if not clean: return
    fname = None
    for attempt in range(3):
        try:
            tts = gTTS(text=clean, lang="en", tld="co.uk")
            with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as f:
                tts.save(f.name); fname = f.name
            break
        except Exception as e:
            time.sleep(0.5); fname = None
    if not fname:
        console.print("  [dim]Voice unavailable[/dim]")
        return
    try:
        _speaking.set()
        t = 0.0
        play_thread = threading.Thread(target=playsound, args=(fname,), daemon=True)
        play_thread.start()
        while play_thread.is_alive():
            if _stop_speaking.is_set(): break
            wave_str = fake_wave_frame(t); t += 0.1
            wv = f"  SUDO ▶  {wave_str}"
            cols = shutil.get_terminal_size((120, 20)).columns
            sys.stdout.write("\r\x1b[2K" + wv[:cols])
            sys.stdout.flush()
            time.sleep(0.08)
        sys.stdout.write("\r\x1b[2K\n")
        sys.stdout.flush()
        _speaking.clear()
        try: os.unlink(fname)
        except: pass
    except Exception as e:
        _speaking.clear()
        console.print(f"[dim]Playback error: {e}[/dim]")

def beep():
    try:
        sample_rate = 44100; duration = 0.12; freq = 880
        t = np.linspace(0,duration,int(sample_rate*duration))
        wave_arr = (np.sin(2*np.pi*freq*t)*32767*0.3).astype(np.int16)
        with tempfile.NamedTemporaryFile(suffix=".wav",delete=False) as f:
            fname = f.name
        with wave.open(fname,"wb") as wf:
            wf.setnchannels(1); wf.setsampwidth(2)
            wf.setframerate(sample_rate); wf.writeframes(wave_arr.tobytes())
        threading.Thread(target=playsound,args=(fname,),daemon=True).start()
        time.sleep(duration+0.05)
    except: pass

# ── Transcription ─────────────────────────────────────────────────────────────
def transcribe_deepgram(fname):
    cfg = load_cfg()
    key = cfg.get("deepgram_key","")
    if not key: return None
    try:
        with open(fname,"rb") as f:
            r = requests.post(
                "https://api.deepgram.com/v1/listen?model=nova-2&language=en&smart_format=true",
                headers={"Authorization":f"Token {key}","Content-Type":"audio/wav"},
                data=f.read(),timeout=10)
        if r.status_code != 200:
            log_error(f"Deepgram returned {r.status_code}", r.text)
            return None
        data = r.json()
        return data.get("results", {}).get("channels", [{}])[0].get("alternatives", [{}])[0].get("transcript")
    except Exception as e:
        log_error("Deepgram transcription failed", e)
        return None

def transcribe(fname):
    text = transcribe_deepgram(fname)
    if not text:
        try:
            r = sr.Recognizer()
            with sr.AudioFile(fname) as src:
                audio = r.record(src)
            text = r.recognize_google(audio)
        except: pass
    return text

# ── VAD ───────────────────────────────────────────────────────────────────────
_PA = None

def resolve_mic_index():
    cfg = load_cfg()
    if cfg.get("mic_index") is not None:
        return cfg["mic_index"]
    try:
        pa = pyaudio.PyAudio()
        idx = pa.get_default_input_device_info().get("index", MIC_INDEX)
        pa.terminate()
        return idx
    except Exception as e:
        log_error("Default mic detection failed", e)
        return MIC_INDEX


def choose_sample_rate(mic_index):
    pa = None
    try:
        pa = pyaudio.PyAudio()
        info = pa.get_device_info_by_index(mic_index)
        default_rate = int(info.get("defaultSampleRate", 16000))
        for rate in [default_rate, 16000, 22050, 32000, 44100, 48000]:
            try:
                if pa.is_format_supported(rate,
                                           input_device=mic_index,
                                           input_channels=1,
                                           input_format=pyaudio.paInt16):
                    return rate
            except Exception:
                continue
    except Exception as e:
        log_error("Sample rate detection failed", e)
    finally:
        if pa is not None:
            pa.terminate()
    return 16000


def open_mic_stream():
    global _PA
    if _PA is None:
        _PA = pyaudio.PyAudio()
    mic_index = resolve_mic_index()
    sample_rate = choose_sample_rate(mic_index)
    try:
        stream = _PA.open(
            format=pyaudio.paInt16, channels=1, rate=sample_rate,
            input=True, input_device_index=mic_index, frames_per_buffer=960)
        stream._rate = sample_rate
        return stream
    except Exception as e:
        log_error(f"Open mic stream failed at {sample_rate} Hz", e)
        try:
            for rate in [44100, 48000, 32000, 22050, 16000]:
                if rate == sample_rate:
                    continue
                try:
                    if _PA.is_format_supported(rate,
                                               input_device=mic_index,
                                               input_channels=1,
                                               input_format=pyaudio.paInt16):
                        stream = _PA.open(
                            format=pyaudio.paInt16, channels=1, rate=rate,
                            input=True, input_device_index=mic_index, frames_per_buffer=960)
                        stream._rate = rate
                        return stream
                except Exception:
                    continue
        except Exception as e2:
            log_error("Mic fallback sample rate failed", e2)
        raise

def record_with_vad():
    with _mic_lock:
        return _record_with_vad()

def _record_with_vad():
    stream = open_mic_stream()
    frames=[]; speech_count=0; silence_count=0; recording=False
    pre_buffer=[]; levels=[0]*WAVEFORM_WIDTH
    loop_count = 0

    try:
        while True:
            data = stream.read(1024,exception_on_overflow=False)
            loop_count += 1
            chunk = np.frombuffer(data,dtype=np.int16)
            level = np.abs(chunk).mean()
            levels.append(level)
            if len(levels)>WAVEFORM_WIDTH: levels.pop(0)
            pre_buffer.append(data)
            if len(pre_buffer)>10: pre_buffer.pop(0)

            smoothed = smooth_levels(levels)
            current_level = smoothed[-1]
            noise_floor = max(1.0, sum(levels[-10:]) / min(10, len(levels)))
            speech_threshold = max(VAD_THRESHOLD, noise_floor * 2.0)
            silence_threshold = max(VAD_THRESHOLD * 0.5, noise_floor * 1.1)

            color="yellow" if recording else "green"
            label="● REC  " if recording else "● MIC  "
            wv = render_waveform(smoothed,color,label)
            sys.stdout.write("\r"+" "*120+"\r"); sys.stdout.flush()
            console.print(Text.from_markup(wv),end="\r")

            if not recording:
                if current_level > speech_threshold:
                    speech_count += 1
                    if speech_count >= VAD_SPEECH_FRAMES:
                        recording = True
                        frames = list(pre_buffer)
                        silence_count = 0
                else:
                    speech_count = max(0, speech_count-1)
            else:
                frames.append(data)
                if current_level < silence_threshold:
                    silence_count += 1
                    if silence_count >= VAD_SILENCE_FRAMES:
                        break
                else:
                    silence_count = 0
            if recording and len(frames) > 300:
                break
            if loop_count >= MAX_RECORD_FRAMES:
                break
    finally:
        try:
            stream.stop_stream()
            stream.close()
        except Exception:
            pass

    sys.stdout.write("\n"); sys.stdout.flush()
    return frames

def record_until_enter():
    with _mic_lock:
        stream = open_mic_stream()
        frames=[]
        levels = [0.0] * WAVEFORM_WIDTH
        stop_event = threading.Event()
        silence_count = 0
        speech_seen = False

        def wait_for_enter():
            try:
                input()
            except (EOFError, KeyboardInterrupt):
                pass
            stop_event.set()

        threading.Thread(target=wait_for_enter,daemon=True).start()
        try:
            while not stop_event.is_set() and len(frames) < MAX_RECORD_FRAMES:
                try:
                    data = stream.read(960,exception_on_overflow=False)
                except KeyboardInterrupt:
                    stop_event.set()
                    break
                except Exception as e:
                    log_error("Recording read failed", e)
                    break
                frames.append(data)
                try:
                    chunk = np.frombuffer(data,dtype=np.int16)
                    level = float(np.abs(chunk).mean())
                except Exception:
                    level = 0.0
                levels.append(level)
                if len(levels) > WAVEFORM_WIDTH: levels.pop(0)

                cfg = load_cfg()
                if WEBRTC_VAD and cfg.get("use_webrtcvad", True):
                    sample_rate = getattr(stream, "_rate", 16000)
                    try:
                        is_speech_frame = WEBRTC_VAD.is_speech(data, sample_rate)
                    except Exception as e:
                        log_error("webrtcvad failure", e)
                        is_speech_frame = level > VAD_THRESHOLD
                else:
                    is_speech_frame = level > VAD_THRESHOLD

                if is_speech_frame:
                    speech_seen = True
                    silence_count = 0
                elif speech_seen:
                    silence_count += 1
                    if silence_count >= VAD_SILENCE_FRAMES:
                        stop_event.set()
                        break

                smoothed = smooth_levels(levels)
                wv = render_waveform(smoothed, label="● REC")
                cols = shutil.get_terminal_size((120, 20)).columns
                sys.stdout.write("\r\x1b[2K" + wv[:cols])
                sys.stdout.flush()
        finally:
            try:
                stream.stop_stream()
                stream.close()
            except Exception:
                pass
            sys.stdout.write("\r\x1b[2K\n")
            sys.stdout.flush()

    return frames, getattr(stream, "_rate", 16000)

# ── Computer control ──────────────────────────────────────────────────────────
def take_screenshot():
    fname = Path.home()/"Desktop"/f"screenshot_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
    r = subprocess.run(["scrot",str(fname)],capture_output=True)
    if r.returncode==0: return f"Screenshot saved to desktop as {fname.name}"
    return "Screenshot failed. Install scrot: sudo apt install scrot"

def get_weather(city="Abuja"):
    try:
        r = requests.get(f"https://wttr.in/{urllib.parse.quote(city)}?format=3",timeout=5)
        return r.text.strip()
    except: return f"Could not get weather for {city}"

def set_volume(level):
    try:
        level = max(0,min(100,int(str(level).replace("%","").strip())))
        subprocess.run(["amixer","-D","pulse","sset","Master",f"{level}%"],capture_output=True)
        return f"Volume set to {level} percent"
    except Exception as e: return f"Could not set volume: {e}"

def execute(a, sudo_obj=None):
    act = a.get("action"); p = a.get("params",{})
    try:
        if act=="open_app":
            subprocess.Popen([p.get("app","")],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        elif act=="open_url": webbrowser.open(p.get("url",""))
        elif act=="search_google":
            webbrowser.open("https://www.google.com/search?q="+urllib.parse.quote(p.get("query","")))
        elif act=="search_youtube":
            webbrowser.open("https://www.youtube.com/results?search_query="+urllib.parse.quote(p.get("query","")))
        elif act=="get_news": webbrowser.open("https://news.google.com")
        elif act=="run_command":
            cmd = p.get("command","")
            for player in ["vlc ","mpv "]:
                if cmd.startswith(player):
                    path = str(Path(cmd[len(player):].strip().replace("~",str(Path.home()))).expanduser())
                    subprocess.Popen(["xdg-open",path],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                    return
            r = subprocess.run(cmd,shell=True,capture_output=True,text=True,timeout=300)
            out=(r.stdout or r.stderr or "").strip()
            if out: console.print(Panel(out,title="[dim]output[/dim]",border_style="dim"))
        elif act=="screenshot":
            msg = take_screenshot()
            console.print(f"  [dim]{msg}[/dim]")
        elif act=="weather":
            msg = get_weather(p.get("city","Abuja"))
            console.print(f"  [dim]{msg}[/dim]")
            return msg
        elif act=="set_volume":
            msg = set_volume(p.get("level",50))
            return msg
        elif act=="list_files":
            path = str(Path(p.get("path","~/Desktop")).expanduser())
            try:
                files = os.listdir(path)
                msg = ", ".join(files[:30])
                console.print(Panel(msg,title="[dim]files[/dim]",border_style="dim"))
                return msg
            except Exception as e: return f"Could not list: {e}"
        elif act=="list_dir":
            path = str(Path(p.get("path","~/Desktop")).expanduser())
            try:
                files = sorted(os.listdir(path))
                msg = ", ".join(files[:30])
                console.print(Panel(msg,title="[dim]directory[/dim]",border_style="dim"))
                return msg
            except Exception as e: return f"Could not list: {e}"
        elif act=="create_folder":
            folder = Path(p.get("path","~/Desktop")).expanduser()/p.get("name","new_folder")
            folder.mkdir(parents=True,exist_ok=True)
            return f"Folder created"
        elif act=="play_video":
            raw = p.get("path","").replace("~",str(Path.home()))
            path = str(Path(raw).expanduser().resolve())
            console.print(f"  [dim]Playing: {path}[/dim]")
            subprocess.Popen(["xdg-open",path],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        elif act=="get_ip":
            r = subprocess.run(["hostname","-I"],capture_output=True,text=True)
            msg = f"Your IP: {r.stdout.strip()}"
            console.print(f"  [dim]{msg}[/dim]")
            return msg
        elif act=="lock_screen":
            subprocess.Popen(["xdg-screensaver","lock"])
        elif act=="wallpaper":
            img = str(Path(p.get("path","")).expanduser().resolve())
            subprocess.run(["gsettings","set","org.gnome.desktop.background","picture-uri",f"file://{img}"],capture_output=True)
            subprocess.run(["gsettings","set","org.gnome.desktop.background","picture-uri-dark",f"file://{img}"],capture_output=True)
            return f"Wallpaper changed"
        elif act=="reminder":
            mins = p.get("minutes",5); msg = p.get("message","reminder")
            def remind():
                time.sleep(int(mins)*60)
                console.print(f"\n  [bold yellow]⏰ REMINDER[/bold yellow]  {msg}\n")
                speak(f"Reminder sir. {msg}")
            threading.Thread(target=remind,daemon=True).start()
            return f"Reminder set for {mins} minutes"
    except FileNotFoundError:
        console.print(f"[red]App not found: {p.get('app')}[/red]")
    except Exception as e:
        console.print(f"[red]Action error: {e}[/red]")

def parse_action(text):
    text = text.strip()
    depth=0; start=-1; candidates=[]
    for i,ch in enumerate(text):
        if ch=="{":
            if depth==0: start=i
            depth+=1
        elif ch=="}":
            depth-=1
            if depth==0 and start!=-1:
                candidates.append(text[start:i+1]); start=-1
    for c in candidates:
        try:
            d=json.loads(c)
        except Exception:
            try:
                d=ast.literal_eval(c)
            except Exception:
                d=None
        if isinstance(d, dict) and "action" in d:
            return d
    return None

# ── Boot ──────────────────────────────────────────────────────────────────────
def boot():
    console.clear()
    art = Text()
    art.append("\n")
    art.append("  ███████╗██╗   ██╗██████╗  ██████╗ \n",style="bold green")
    art.append("  ██╔════╝██║   ██║██╔══██╗██╔═══██╗\n",style="bold green")
    art.append("  ███████╗██║   ██║██║  ██║██║   ██║\n",style="bold green")
    art.append("  ╚════██║██║   ██║██║  ██║██║   ██║\n",style="bold green")
    art.append("  ███████║╚██████╔╝██████╔╝╚██████╔╝\n",style="bold green")
    art.append("  ╚══════╝ ╚═════╝ ╚═════╝  ╚═════╝ \n",style="bold green")
    art.append("\n")
    art.append("  Personal AI Assistant  //  Kali Linux\n",style="dim")
    art.append("  Chat + Voice  //  Deepgram  //  Groq\n",style="dim")
    art.append("\n")
    console.print(Panel(art,border_style="green",box=box.DOUBLE))
    for s in ["Connecting to Groq...","Loading voice engine...","All systems online."]:
        with Live(Spinner("dots",text=f"  {s}",style="green"),console=console,refresh_per_second=10):
            time.sleep(0.6)
    console.print()

# ── AI Core ───────────────────────────────────────────────────────────────────
class Sudo:
    def __init__(self, groq_key, together_key=""):
        self.groq = Groq(api_key=groq_key)
        self.together_key = together_key
        self.history = []
        self.started = datetime.datetime.now()
        self.voice_enabled = True
        self.stt_engine = "deepgram"
        self.memory = load_memory()
        self.mem_context = memory_to_context(self.memory)
        self.busy = False

    def ask_together(self, messages):
        if not self.together_key: return None
        try:
            r = requests.post(
                "https://api.together.xyz/v1/chat/completions",
                headers={"Authorization":f"Bearer {self.together_key}","Content-Type":"application/json"},
                json={"model":"meta-llama/Llama-3.3-70B-Instruct-Turbo","messages":messages,"max_tokens":512},
                timeout=30)
            return r.json()["choices"][0]["message"]["content"].strip()
        except: return None

    def chat(self, text, voice_response=False):
        self.busy = True
        stamp = datetime.datetime.now().strftime("%A %d %B %Y, %H:%M:%S")

        # Memory extraction
        mem_reply = extract_memory(text, self.memory)
        if mem_reply:
            self.mem_context = memory_to_context(self.memory)
            console.print(f"\n  [bold green]SUDO[/bold green]  [dim]//[/dim]  {mem_reply}\n")
            if voice_response and self.voice_enabled: speak(mem_reply)
            self.busy = False
            return

        # Build context
        full_input = f"[{stamp}]\n{text}"

        # Inject desktop files
        try:
            desktop_files = os.listdir(Path.home()/"Desktop")
            full_input += f"\n[Desktop files: {', '.join(desktop_files)}]"
        except: pass

        # Inject anime library if relevant
        if any(k in text.lower() for k in ["play","watch","episode","anime","movie"]):
            try:
                anime_path = Path.home()/"Videos"/"Anime"
                if anime_path.exists():
                    lib = {}
                    for folder in os.listdir(anime_path):
                        fp = anime_path/folder
                        if fp.is_dir(): lib[folder] = sorted(os.listdir(fp))
                    full_input += f"\n[Anime library: {json.dumps(lib)}]"
            except: pass

        # Inject system info if relevant
        if any(k in text.lower() for k in ["cpu","ram","battery","disk","system","performance","charging"]):
            info = get_system_info()
            full_input += f"\n[System: {format_system_info(info)}]"

        self.history.append({"role":"user","content":full_input})

        sys_prompt = SYSTEM
        if self.mem_context:
            sys_prompt += f"\n\n{self.mem_context}"

        messages = [{"role":"system","content":sys_prompt}]+self.history
        response = ""
        tts_ready = threading.Event()
        tts_file = [None]

        with Live(Spinner("dots",text="  Sudo is thinking...",style="green"),
                  console=console,refresh_per_second=10) as live:
            try:
                r = self.groq.chat.completions.create(
                    model="llama-3.3-70b-versatile",
                    messages=messages, max_tokens=512, temperature=0.7)
                response = r.choices[0].message.content.strip()
                live.update(Text(""))
            except Exception as e:
                live.update(Text(""))
                err = str(e)
                if "429" in err or "rate_limit" in err.lower():
                    console.print("\n  [yellow]⚠ Groq limit reached — trying Together AI...[/yellow]")
                    response = self.ask_together(messages) or ""
                    if not response:
                        console.print("  [red]Both engines unavailable. Try again later.[/red]\n")
                        self.history.pop(); self.busy=False; return
                else:
                    console.print(f"[red]Error: {err}[/red]")
                    self.history.pop(); self.busy=False; return

        self.history.append({"role":"assistant","content":response})
        action = parse_action(response)

        def gen_tts(t):
            act = parse_action(t)
            st = act.get("response","Done.") if act else t
            st = st.replace("*","").replace("#","").replace("`","").replace("_","")
            try:
                tts = gTTS(text=st,lang="en",tld="co.uk")
                with tempfile.NamedTemporaryFile(suffix=".mp3",delete=False) as f:
                    tts.save(f.name); tts_file[0]=f.name
                tts_ready.set()
            except: tts_ready.set()

        if voice_response and self.voice_enabled:
            threading.Thread(target=gen_tts,args=(response,),daemon=True).start()

        if action:
            msg = action.get("response","Done.")
            console.print(f"\n  [bold green]SUDO[/bold green]  [dim]//[/dim]  {msg}\n")
            execute(action, self)
        else:
            console.print(f"\n  [bold green]SUDO[/bold green]  [dim]//[/dim]  {response}\n")

        if voice_response and self.voice_enabled:
            tts_ready.wait(timeout=8)
            if tts_file[0]:
                _stop_speaking.clear()
                speak_thread = threading.Thread(target=speak,args=(response if not action else action.get("response",""),),daemon=True)
                # Already generated via gen_tts, just play
                try:
                    _speaking.set()
                    t2 = 0.0
                    play_t = threading.Thread(target=playsound,args=(tts_file[0],),daemon=True)
                    play_t.start()
                    while play_t.is_alive():
                        if _stop_speaking.is_set(): break
                        ws = fake_wave_frame(t2); t2+=0.1
                        wv = f"  [cyan]SUDO ▶[/cyan]  [cyan]{ws}[/cyan]"
                        sys.stdout.write("\r"+" "*120+"\r"); sys.stdout.flush()
                        console.print(Text.from_markup(wv),end="\r")
                        time.sleep(0.08)
                    sys.stdout.write("\n"); sys.stdout.flush()
                    _speaking.clear()
                    try: os.unlink(tts_file[0])
                    except: pass
                except Exception as e:
                    _speaking.clear()
                    console.print(f"[dim]Playback error: {e}[/dim]")

        self.busy = False

    def uptime(self):
        d=datetime.datetime.now()-self.started; m,s=divmod(int(d.total_seconds()),60)
        return f"{m}m {s}s"

# ── Mute listener ─────────────────────────────────────────────────────────────
def mute_listener(sudo, stop_event):
    pa = pyaudio.PyAudio()
    while not stop_event.is_set() and sudo.muted:
        try:
            stream = pa.open(format=pyaudio.paInt16,channels=1,rate=16000,
                             input=True,input_device_index=MIC_INDEX,frames_per_buffer=1024)
            frames=[]
            for _ in range(32):
                frames.append(stream.read(1024,exception_on_overflow=False))
            stream.stop_stream(); stream.close()
            with tempfile.NamedTemporaryFile(suffix=".wav",delete=False) as wf: fname=wf.name
            with wave.open(fname,"wb") as wf:
                wf.setnchannels(1); wf.setsampwidth(2)
                wf.setframerate(16000); wf.writeframes(b"".join(frames))
            text = transcribe_deepgram(fname) or ""
            try: os.unlink(fname)
            except: pass
            if any(w in text.lower() for w in ["unmute","hey sudo","activate"]):
                sudo.muted=False
                console.print("\n  [bold green]SUDO[/bold green]  [dim]//[/dim]  Unmuted. Listening again.\n")
                speak("Unmuted. Listening again, sir.")
        except: time.sleep(0.5)

# ── Voice mode ────────────────────────────────────────────────────────────────
def get_time_greeting():
    hour = datetime.datetime.now().hour
    if 5 <= hour < 12:
        return "Good morning sir."
    if 12 <= hour < 17:
        return "Good afternoon sir."
    return "Good evening sir."


def voice_mode(sudo):
    console.print("\n  [bold green]SUDO[/bold green]  [dim]//[/dim]  Voice mode. Press [white]Ctrl+C[/white] to return to chat.\n")
    console.print("  [dim]Press Enter to start recording, then press Enter again to stop. Use Ctrl+C at any time to return to chat.\n")
    speak(get_time_greeting())

    try:
        while True:
            if sudo.busy or getattr(sudo,"muted",False):
                time.sleep(0.1); continue

            try:
                cmd = input("\n  [bold cyan]Voice command[/bold cyan] (Enter to record, exit to quit): ").strip().lower()
            except KeyboardInterrupt:
                console.print("\n\n  [bold green]SUDO[/bold green]  [dim]//[/dim]  Back to chat mode.\n")
                return
            except EOFError:
                continue

            if cmd in ["exit","quit","back"]:
                console.print("\n  [bold green]SUDO[/bold green]  [dim]//[/dim]  Back to chat mode.\n")
                return
            if cmd != "":
                continue

            console.print("\n  [bold green]●[/bold green] [green]Recording... press Enter again when done. Ctrl+C returns to chat.[/green]\n")
            try:
                frames, sample_rate = record_until_enter()
            except KeyboardInterrupt:
                console.print("\n  [bold green]SUDO[/bold green]  [dim]//[/dim]  Recording cancelled. Back to chat mode.\n")
                return

            if not frames:
                console.print("  [dim]No audio captured.[/dim]\n")
                continue

            _stop_speaking.set()
            time.sleep(0.5)
            _stop_speaking.clear()
            time.sleep(0.3)
            beep()
            time.sleep(0.5)
            console.print("\n  [dim]Transcribing...[/dim]")

            with tempfile.NamedTemporaryFile(suffix=".wav",delete=False) as wf: fname=wf.name
            with wave.open(fname,"wb") as wf:
                wf.setnchannels(1); wf.setsampwidth(2)
                wf.setframerate(sample_rate); wf.writeframes(b"".join(frames))

            text = transcribe(fname)
            try: os.unlink(fname)
            except: pass

            if not text or len(text.strip())<2:
                console.print("  [dim]Didn't catch that.[/dim]\n")
                continue

            low = text.lower().strip()
            noise = ["you","the","a","i","hmm","um","uh","ah","oh"]
            if low in noise:
                console.print("  [dim]Background noise.[/dim]\n")
                continue

            if any(w in low for w in ["mute","go silent","be quiet"]):
                sudo.muted=True
                console.print(f"\n  [bold green]SUDO[/bold green]  [dim]//[/dim]  Muted. Say unmute to reactivate.\n")
                speak("Muted. Say unmute whenever you need me.")
                threading.Thread(target=mute_listener,args=(sudo,threading.Event()),daemon=True).start()
                continue

            console.print(f"  [bold cyan]You[/bold cyan]  [dim]//[/dim]  {text}\n")
            sudo.chat(text,voice_response=True)

    except Exception as e:
        console.print(f"\n  [red]Voice error: {e} — returning to chat[/red]\n")

# ── Chat mode ─────────────────────────────────────────────────────────────────
def chat_mode(sudo):
    console.print("  [dim]Type normally  //  [white]vv[/white] → voice  //  [white]exit[/white] → quit[/dim]\n")

    while True:
        try:
            user_input = Prompt.ask("  [bold cyan]You[/bold cyan]").strip()
            if not user_input: continue
            low = user_input.lower()

            if low in ["exit","quit","bye","shutdown"]: return "exit"
            elif low in ["vv","voice"]: return "voice"
            elif low in ["help","?"]:
                console.print(Panel(Markdown(
                    "## SUDO Commands\n\n"
                    "**Modes:** `vv` → voice | `Ctrl+C` in voice → chat\n\n"
                    "**Memory:** *my name is X* · *remember that I...* · `forget all`\n\n"
                    "**Computer:** open apps · search youtube/google · open URLs · run commands\n\n"
                    "**Media:** *play episode 1 of baki* · *list my anime*\n\n"
                    "**System:** `system` · *battery* · *cpu* · *ram*\n\n"
                    "**Skills:** *take a screenshot* · *weather in Abuja* · *set volume to 70*\n"
                    "*remind me in 10 minutes to...* · *lock the screen* · *what's my ip*\n\n"
                    "**Voice:** `mute` · `unmute` · `voice on/off`\n"
                    "**Config:** `settings` · `set mic index N` · `set webrtcvad on/off`\n\n"
                    "`clear` · `reset` · `uptime` · `exit`"
                ),title="[green]SUDO Help[/green]",border_style="green"))
            elif low=="system":
                info = get_system_info()
                msg = format_system_info(info)
                console.print(f"\n  [bold green]SUDO[/bold green]  [dim]//[/dim]  {msg}\n")
            elif low.startswith("remember "):
                fact = user_input[9:].strip()
                sudo.memory["facts"].append(fact)
                save_memory(sudo.memory)
                sudo.mem_context = memory_to_context(sudo.memory)
                console.print(f"\n  [bold green]SUDO[/bold green]  [dim]//[/dim]  Remembered: {fact}\n")
            elif low=="forget all":
                sudo.memory={"facts":[],"name":"","summary":""}
                save_memory(sudo.memory); sudo.mem_context=""
                console.print("\n  [bold green]SUDO[/bold green]  [dim]//[/dim]  Memory wiped.\n")
            elif low in ["voice off","mute voice"]:
                sudo.voice_enabled=False
                console.print("\n  [bold green]SUDO[/bold green]  [dim]//[/dim]  Voice output off.\n")
            elif low in ["voice on","unmute voice"]:
                sudo.voice_enabled=True
                console.print("\n  [bold green]SUDO[/bold green]  [dim]//[/dim]  Voice output on.\n")
            elif low=="settings" or low=="config":
                cfg = load_cfg()
                msg = (
                    f"mic_index: {cfg.get('mic_index')}\n"
                    f"use_webrtcvad: {cfg.get('use_webrtcvad')}\n"
                    f"debug: {cfg.get('debug')}\n"
                    f"voice_enabled: {sudo.voice_enabled}\n"
                )
                console.print(Panel(msg, title="[green]SUDO Settings[/green]", border_style="green"))
            elif low.startswith("set mic index"):
                parts = low.split()
                try:
                    idx = int(parts[-1])
                    cfg = load_cfg(); cfg['mic_index'] = idx; save_cfg(cfg)
                    console.print(f"\n  [bold green]SUDO[/bold green]  [dim]//[/dim]  Mic index set to {idx}.\n")
                except Exception:
                    console.print("\n  [red]Invalid mic index. Use a number.[/red]\n")
            elif low.startswith("set webrtcvad"):
                enabled = "on" in low or "true" in low or "yes" in low
                cfg = load_cfg(); cfg['use_webrtcvad'] = enabled; save_cfg(cfg)
                console.print(f"\n  [bold green]SUDO[/bold green]  [dim]//[/dim]  webrtcvad set to {enabled}.\n")
            elif low=="clear": console.clear()
            elif low in ["reset","forget"]:
                sudo.history=[]
                console.print("\n  [bold green]SUDO[/bold green]  [dim]//[/dim]  Conversation cleared.\n")
            elif low=="uptime":
                console.print(f"\n  [bold green]SUDO[/bold green]  [dim]//[/dim]  Uptime: {sudo.uptime()}\n")
            elif low in ["mute","muted"]:
                sudo.muted=True
                console.print("\n  [bold green]SUDO[/bold green]  [dim]//[/dim]  Muted.\n")
            elif low in ["unmute","unmuted"]:
                sudo.muted=False
                console.print("\n  [bold green]SUDO[/bold green]  [dim]//[/dim]  Unmuted.\n")
            else:
                sudo.chat(user_input, voice_response=False)

        except KeyboardInterrupt:
            console.print(); return "exit"

# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    boot()
    key = get_key()
    cfg = load_cfg()
    together_key = cfg.get("together_key","")

    sudo = Sudo(key, together_key)
    sudo.muted = False

    if cfg.get("deepgram_key"):
        console.print("  [green]✓ Deepgram STT active[/green]")
    else:
        console.print("  [yellow]No Deepgram key — using Google STT fallback[/yellow]")

    if together_key:
        console.print("  [green]✓ Together AI backup active[/green]")
    else:
        console.print("  [dim]No Together AI key — Groq only[/dim]")

    if sudo.memory["name"]:
        console.print(f"  [green]✓ Memory loaded — Hello {sudo.memory['name']}[/green]")
    elif sudo.memory["facts"]:
        console.print(f"  [green]✓ Memory loaded — {len(sudo.memory['facts'])} facts[/green]")

    console.print("  [dim]Chat mode — type [white]vv[/white] for voice[/dim]\n")
    console.print("  [bold green]SUDO[/bold green]  [dim]//[/dim]  Online and ready, sir.\n")

    while True:
        result = chat_mode(sudo)
        if result=="exit":
            console.print(f"\n  [bold green]SUDO[/bold green]  [dim]//[/dim]  Shutting down. {sudo.uptime()}. Goodbye, sir.\n")
            speak("Shutting down. Goodbye, sir.")
            break
        elif result=="voice":
            voice_mode(sudo)

if __name__ == "__main__":
    main()
