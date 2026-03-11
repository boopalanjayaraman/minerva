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

sudo apt install -y \
    python3.11 python3.11-venv python3-pip \
    portaudio19-dev \
    python3-picamera2 \
    git \
    alsa-utils
```

---

## Step 4 — Enable the Pi Camera

```bash
sudo raspi-config
```

Navigate: **Interface Options → Camera → Enable → Finish → Reboot**

After reboot, SSH back in:
```bash
ssh pi@<pi-ip-address>
```

Verify camera works:
```bash
libcamera-hello --timeout 2000
# Should show a brief camera preview without errors
```

---

## Step 5 — Clone the repo and set up the hardware client

```bash
git clone https://github.com/your-org/minerva.git
cd minerva/hardware

python3.11 -m venv .venv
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
BACKEND_HTTP_URL=http://<your-backend-ip>:8000
BACKEND_WS_URL=ws://<your-backend-ip>:8000
API_KEY=<raw-key-from-step-6>
```

Save: `Ctrl+O`, Enter, `Ctrl+X`

---

## Step 8 — Add wake word models

The hardware client needs three `.onnx` model files for wake word detection.
Place them in `~/minerva/hardware/models/`:

```
models/start_session.onnx
models/capture_photo.onnx
models/end_session.onnx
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
[minerva] Ready. Say 'start session' to begin.
```

Say **"start session"** → the Pi calls the backend, opens the WebSocket, and starts streaming.
Say **"capture photo"** → camera captures and uploads to backend.
Say **"end session"** → session ends, Gemini generates SOAP note.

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
