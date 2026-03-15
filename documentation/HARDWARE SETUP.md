# Minerva — Pi Zero 2W Setup Guide

Complete guide for someone setting up a Raspberry Pi Zero 2W for the first time.

---

## What you need

- Raspberry Pi Zero 2W
- microSD card (16 GB+, Class 10)
- USB microphone
- Pi Camera Module v2 (CSI ribbon cable)
- USB audio adapter + earphone (for speaker output)
- USB hub (Pi Zero has only 1 micro-USB port — you need a hub for mic + keyboard)
- A computer to flash the SD card
- Your home WiFi credentials

---

## Step 1 — Flash Raspberry Pi OS to the SD card

On your Mac/PC:

1. Download **Raspberry Pi Imager**: https://www.raspberrypi.com/software/
2. Insert the microSD card into your computer.
3. Open Raspberry Pi Imager:
   - **Device**: Raspberry Pi Zero 2W
   - **OS**: Raspberry Pi OS Lite (64-bit) — under "Raspberry Pi OS (other)"
   - **Storage**: your microSD card
4. Click the **gear icon** (Advanced options) before writing:
   - Enable SSH: checked, "Use password authentication"
   - Set username: `pi`, password: choose something memorable
   - Configure WiFi: enter your WiFi name and password
   - Set locale/timezone
5. Click **Save**, then **Write**.
6. Wait for it to finish, then eject the card.

---

## Step 2 — First boot

1. Insert the microSD card into the Pi Zero 2W.
2. Connect power (micro-USB cable to a 5V/2A+ USB power bank or charger).
3. Wait ~60 seconds for first boot.
4. Find the Pi's IP address:
   - Log into your router's admin page and look for "pi" in the device list, **or**
   - Use a network scanner app (e.g. "Fing" on your phone)
5. SSH from your Mac/PC terminal:
   ```bash
   ssh pi@<pi-ip-address>
   # e.g. ssh pi@192.168.1.45
   # Accept the fingerprint prompt, enter your password
   ```

---

## Step 3 — System update and dependencies

```bash
sudo apt update && sudo apt upgrade -y

# Check your Python version first:
python3 --version
# Bookworm ships with Python 3.11, Bullseye with 3.9 — use whichever is installed

sudo apt install -y \
    python3-venv python3-pip \
    portaudio19-dev \
    python3-picamera2 \
    git \
    alsa-utils
```

---

## Step 4 — Enable the Pi Camera

> **Bookworm (Python 3.11+):** The camera option was removed from `raspi-config` because
> the camera stack is enabled by default. Skip straight to the verify step below.
> Note: On Bookworm, `libcamera-*` commands have been renamed to `rpicam-*`.

**Bullseye only** (older OS):
```bash
sudo raspi-config
# Navigate: Interface Options → Camera → Enable → Finish → Reboot
ssh pi@<pi-ip-address>
```

Verify camera works:
```bash
rpicam-hello --timeout 2000 --nopreview
# Should complete without errors on a headless (Lite) system
```

If the camera is not detected, check:
1. Ribbon cable is fully seated (silver contacts face toward the board on Pi Zero)
2. `camera_auto_detect=1` is set in `/boot/firmware/config.txt` (add it and reboot if missing)

---

## Step 4b — Set up Bluetooth audio (microphone and/or speaker)

If using Bluetooth audio devices instead of (or in addition to) USB:

### Install Bluetooth packages

```bash
sudo apt install -y bluez pulseaudio pulseaudio-module-bluetooth
```

### Enable and start Bluetooth service

```bash
sudo systemctl enable bluetooth
sudo systemctl start bluetooth

# Verify Bluetooth is running
sudo systemctl status bluetooth
```

### Pair a Bluetooth device

```bash
bluetoothctl
```

Inside the `bluetoothctl` interactive shell:

```
power on
agent on
default-agent
scan on
```

Wait until your Bluetooth mic/speaker appears in the scan list (e.g. `[NEW] Device AA:BB:CC:DD:EE:FF MyBluetoothMic`), then:

```
pair AA:BB:CC:DD:EE:FF
trust AA:BB:CC:DD:EE:FF
connect AA:BB:CC:DD:EE:FF
scan off
exit
```

> Replace `AA:BB:CC:DD:EE:FF` with your device's actual MAC address shown in the scan output.

### Set Bluetooth audio as default (PulseAudio)

```bash
# List audio sinks (speakers) and sources (microphones)
pactl list short sinks
pactl list short sources

# Set your Bluetooth device as default
pactl set-default-sink <bluetooth-sink-name>
pactl set-default-source <bluetooth-source-name>
```

### Auto-reconnect on boot

Trusted devices reconnect automatically after pairing. To ensure PulseAudio starts on boot:

```bash
systemctl --user enable pulseaudio
systemctl --user start pulseaudio
```

### Verify Bluetooth audio

```bash
# Test microphone (records 5 seconds via Bluetooth mic)
arecord -d 5 -r 16000 -c 1 -f S16_LE /tmp/bt_test.wav

# Play back via Bluetooth speaker
aplay /tmp/bt_test.wav
```

---

## Step 5 — Get the code and set up the hardware client

### Option A — Clone from Git

```bash
git clone https://github.com/your-org/minerva.git
cd minerva/hardware
```

### Option B — Copy from your development machine (no Git required)

On the Pi:
```bash
mkdir -p ~/minerva/hardware
```

From your Mac/PC:
```bash
scp -r /path/to/minerva/hardware/* pi@<pi-ip-address>:~/minerva/hardware/
```

Then SSH into the Pi:
```bash
ssh pi@<pi-ip-address>
cd ~/minerva/hardware
```

### Set up Python environment

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

> **Note:** `picamera2` is installed via `apt` (Step 3), not pip. The `requirements.txt` leaves it out intentionally.

---

## Step 6 — Generate a device API key

On your **backend machine** (not the Pi):

```bash
cd backend
source .venv/bin/activate
python scripts/create_device_key.py
```

This prints two values:
- **Raw key** → copy this to the Pi's `.env` as `API_KEY`
- **Hash** → paste this into `backend/.env` as `DEVICE_API_KEY_HASH`, then restart the backend

---

## Step 7 — Configure the Pi

```bash
# Still in ~/minerva/hardware
cp .env.example .env
nano .env
```

Fill in:
```
# For Cloud Run deployment:
BACKEND_HTTP_URL=https://<your-cloud-run-url>
BACKEND_WS_URL=wss://<your-cloud-run-url>

# For local backend:
# BACKEND_HTTP_URL=http://<your-backend-ip>:8000
# BACKEND_WS_URL=ws://<your-backend-ip>:8000

API_KEY=<raw-key-from-step-6>
```

> **Note:** Cloud Run uses `https://` and `wss://` (not `http://` and `ws://`).

Save: `Ctrl+O`, Enter, `Ctrl+X`

---

## Step 8 — Add wake word models

The hardware client needs five `.onnx` model files for wake word detection.
Place them in `~/minerva/hardware/models/`:

```
models/start_session.onnx    # "Minerva New Session"   → starts clinical session
models/capture_photo.onnx    # "Minerva Capture Photo"  → captures photo (clinical only)
models/end_session.onnx      # "Minerva End Session"    → ends clinical session
models/new_question.onnx     # "Minerva New Question"   → starts quick consult session
models/end_question.onnx     # "Minerva End Question"   → ends quick consult session
```

**To train custom models**, follow the OpenWakeWord training guide:
https://github.com/dscripka/openWakeWord/tree/main/docs/training.md

For a quick demo/hackathon, you can use any existing OpenWakeWord `.onnx` models and
rename them to match the filenames above, or edit `wake_word_detector.py` to use
built-in model names (e.g. `"hey_mycroft"`) by changing `MODEL_FILES` and `EVENT_MAP`.

---

## Step 9 — Verify audio devices

```bash
# List all audio devices
python3 -c "
import pyaudio
pa = pyaudio.PyAudio()
for i in range(pa.get_device_count()):
    d = pa.get_device_info_by_index(i)
    print(i, d['name'], 'in:', d['maxInputChannels'], 'out:', d['maxOutputChannels'])
pa.terminate()
"

# Test microphone (records 5 seconds, then plays back)
arecord -d 5 -r 16000 -c 1 -f S16_LE /tmp/test.wav
aplay /tmp/test.wav

# Test speaker
speaker-test -t sine -f 440 -c 1 -l 1
```

---

## Step 10 — Test run

```bash
cd ~/minerva/hardware
source .venv/bin/activate
python main.py
```

Expected output:
```
[wake]    Detector started — listening for wake words.
[mic]     Reader started.
[player]  Audio player started.
[minerva] Ready. Listening for wake words...
```

### Clinical Session (audio + video streaming)
Say **"Minerva New Session"** → starts clinical session, streams audio + video to backend.
Say **"Minerva Capture Photo"** → camera captures and uploads photo as attachment.
Say **"Minerva End Session"** → ends session, Gemini generates SOAP note.

### Quick Consult (audio only, no video)
Say **"Minerva New Question"** → starts quick consult session, streams audio only.
Say **"Minerva End Question"** → ends quick consult, generates brief summary.

Press `Ctrl+C` to stop manually.

---

## Step 11 — Autostart on boot (optional but recommended)

```bash
sudo cp ~/minerva/hardware/minerva.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable minerva
sudo systemctl start minerva
```

Check it's running:
```bash
sudo systemctl status minerva
```

Watch live logs:
```bash
journalctl -u minerva -f
```

Stop / restart:
```bash
sudo systemctl stop minerva
sudo systemctl restart minerva
```

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `ssh: Connection refused` | Wait longer for first boot; check the Pi has power |
| `No module named 'pyaudio'` | `sudo apt install portaudio19-dev` then `pip install pyaudio` |
| `No module named 'picamera2'` | `sudo apt install python3-picamera2` |
| Microphone not found | Check USB mic is connected; run `arecord -l` to list devices |
| Camera error | Run `sudo raspi-config` → enable camera; ensure ribbon cable is fully seated |
| Backend connection refused | Ensure backend is running; check `BACKEND_HTTP_URL` in `.env` |
| Wake word never fires | Lower `WAKE_WORD_THRESHOLD` to `0.5` in `.env`; check mic is working |
| `onnxruntime` install fails | Try `pip install onnxruntime-lite` for lower memory usage |

---

## Hardware wiring summary

```
Pi Zero 2W
  └── CSI port  ──────── Pi Camera Module v2 (ribbon cable)
  └── micro-USB ──────── USB hub
                            ├── USB microphone
                            └── USB audio adapter ──── earphone/speaker
  └── micro-USB (PWR) ── 5V/2A USB power bank
```
