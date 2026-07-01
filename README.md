# SUDO 🐧

> A JARVIS-style personal AI assistant for Kali Linux — calm, precise, voice-first.

SUDO is a terminal-based AI assistant that lives on your Linux box, listens to you, talks back, and actually *does* things — opens apps, runs commands, plays your anime, checks the weather, takes screenshots, and remembers who you are between sessions.

## Features

- 🎙️ **Voice-first interaction** — press Enter to record, get a live waveform, and SUDO transcribes and responds
- 🗣️ **Natural British voice output** via gTTS + mpg123
- 🧠 **Persistent memory** — remembers your name and facts about you across sessions (`~/.sudo_memory.json`)
- ⚡ **Groq-powered brain** (llama-3.3-70b-versatile) with optional Together AI backup
- 🎯 **Real system actions** — not just chat:
  - Open apps / URLs
  - Search Google / YouTube
  - Run shell commands
  - Take screenshots
  - Check weather, IP, battery, CPU, RAM, disk
  - Set volume, change wallpaper, lock screen
  - Create folders, list files/directories
  - Play local video files (built for browsing an anime library)
  - Set reminders
- 🗣️ **Deepgram nova-2 transcription** with Google Speech Recognition as a fallback
- 🎚️ **Configurable mic index & sample rate**, with automatic fallback detection
- 💬 **Two modes**: type in chat mode, or say `vv` to switch to voice mode
- 🔇 Mute/unmute, mid-speech interruption, and a debug log for troubleshooting

## Requirements

- Linux (built and tested on Kali Linux / GNOME)
- Python 3.9+
- `mpg123` installed system-wide (`sudo apt install mpg123`)
- A [Groq API key](https://console.groq.com) (free)
- Optional: a [Deepgram API key](https://deepgram.com) for better transcription

Python dependencies (auto-installed on first run if missing):
```
groq
rich
gTTS
pyaudio
numpy
SpeechRecognition
webrtcvad
requests
```

## Installation

```bash
git clone https://github.com/<your-username>/sudo.git
cd sudo
sudo apt install mpg123 portaudio19-dev python3-pyaudio -y
python3 sudo.py
```

On first run, SUDO will ask for your Groq API key and save it to `~/.sudo_config.json`.

### Optional: alias it

Add this to your `~/.zshrc` (or `~/.bashrc`):

```bash
alias sudo-ai="python3 /path/to/sudo.py"
```

Then just run:

```bash
sudo-ai
```

## Usage

Once running, you're in **chat mode** by default:

| Command | Action |
|---|---|
| *(just type)* | Chat with SUDO |
| `vv` | Switch to voice mode |
| `help` / `?` | Show all commands |
| `remember that ...` | Save a fact to memory |
| `forget all` | Wipe memory |
| `settings` / `config` | View current config |
| `set mic index N` | Set microphone device index |
| `system` | Show CPU / RAM / disk / battery / uptime |
| `mute` / `unmute` | Toggle voice output |
| `clear` | Clear the screen |
| `exit` / `quit` | Shut down |

In **voice mode**, press Enter to start recording, speak, then press Enter again (or wait for silence) to stop. Say "mute" any time to go quiet, or `Ctrl+C` to return to chat mode.

### Example

```
You › play episode 3 of chainsaw man
SUDO // Found it — playing Chainsaw Man episode 3 now.

You › what's the weather like
SUDO // It's 29°C and clear in Abuja right now, sir.

You › remember that I prefer dark mode everywhere
SUDO // Noted. I'll remember that, sir.
```

## Configuration

Config lives in `~/.sudo_config.json`:

```json
{
  "groq_key": "...",
  "deepgram_key": "...",
  "mic_index": 6,
  "use_webrtcvad": true,
  "debug": false
}
```

Memory lives separately in `~/.sudo_memory.json` and grows as you chat.

## Known limitations

- Always-on voice activity detection (VAD) was dropped in favor of Enter-to-activate due to ambient fan/mic noise issues — PRs welcome if you solve this cleanly.
- Mic device index varies by machine; run `settings` to check yours, and `set mic index N` to fix it if audio isn't picking up.

## Roadmap / ideas

- [ ] Wake-word activation ("Hey Sudo")
- [ ] Plugin system for custom actions
- [ ] Better noise-floor calibration for VAD mode

## License

MIT — do whatever you want with it.

## Disclaimer

This is a personal project built for one machine's specific setup (Kali + GNOME + zsh). Expect to tweak paths, mic index, and the action list for your own environment.
