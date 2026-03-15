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

## Step 4b — Set up Bluetooth speaker + USB microphone

The recommended audio setup is **Bluetooth speaker** (for Gemini voice output) + **USB microphone** (for voice input). Most Bluetooth speakers don't support microphone input via A2DP, and the HFP profile (which enables mic) is unreliable on Raspberry Pi OS with PulseAudio.

### Install Bluetooth and audio packages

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

### Pair a Bluetooth speaker

First, ensure Bluetooth is not blocked by rfkill:

```bash
# Check if Bluetooth is blocked
rfkill list

# If "Soft blocked: yes", unblock it
rfkill unblock bluetooth

# Restart the service after unblocking
sudo systemctl restart bluetooth
```

Then start pairing:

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

> If `power on` fails with `org.bluez.Error.Failed`, run `rfkill unblock bluetooth` in a separate terminal and try again.

Wait until your Bluetooth speaker appears in the scan list (e.g. `[NEW] Device AA:BB:CC:DD:EE:FF MySpeaker`), then:

```
pair AA:BB:CC:DD:EE:FF
trust AA:BB:CC:DD:EE:FF
connect AA:BB:CC:DD:EE:FF
scan off
exit
```

> Replace `AA:BB:CC:DD:EE:FF` with your device's actual MAC address shown in the scan output.

### Set Bluetooth speaker as default output

```bash
# If PulseAudio doesn't see the Bluetooth device, reload the module
pactl unload-module module-bluetooth-discover
pactl load-module module-bluetooth-discover

# List audio sinks (speakers)
pactl list short sinks

# Set your Bluetooth speaker as default (use the name from above, e.g. bluez_sink.AA_BB_CC_DD_EE_FF.a2dp_sink)
pactl set-default-sink <bluetooth-sink-name>
```

### Set up USB microphone

Pi Zero 2W has only one micro-USB data port. Connect a **USB OTG adapter** (micro-USB male to USB-A female), then plug in the USB microphone.

```
Pi Zero 2W
  └── micro-USB (data) ── USB OTG adapter ── USB microphone
  └── micro-USB (PWR)  ── power supply
```

> If you need multiple USB devices (mic + keyboard etc.), use the OTG adapter with a USB hub.

Verify the Pi detects the USB mic:

```bash
arecord -l
```

You should see output like:

```
**** List of CAPTURE Hardware Devices ****
card 0: Device [USB PnP Sound Device], device 0: USB Audio [USB Audio]
  Subdevices: 1/1
  Subdevice #0: subdevice #0
```

### Auto-reconnect on boot

Trusted devices reconnect automatically after pairing. To ensure PulseAudio starts on boot:

```bash
systemctl --user enable pulseaudio
systemctl --user start pulseaudio
```

### Verify audio (record via USB mic, play via Bluetooth speaker)

```bash
# Record 5 seconds via USB mic (card 0)
arecord -D plughw:0,0 -d 5 -r 16000 -c 1 -f S16_LE /tmp/test.wav

# Check the file was created
ls -la /tmp/test.wav

# Play back via Bluetooth speaker (routes through PulseAudio)
paplay /tmp/test.wav
```

> **Note:** If `paplay` produces no sound, the Bluetooth sink may have suspended.
> Reload the PulseAudio Bluetooth module and retry:
> ```bash
> pactl unload-module module-bluetooth-discover
> pactl load-module module-bluetooth-discover
> paplay /tmp/test.wav
> ```

> **Warning:** Do not switch your Bluetooth device to the `handsfree_head_unit` (HFP) profile
> via `pactl set-card-profile`. PulseAudio on Raspberry Pi OS lacks HFP backend support,
> and switching to HFP will cause PulseAudio to drop the device entirely. Use a USB mic instead.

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

> **Every-time commands:** Each time you SSH into the Pi to run/test the hardware client, run these three commands:
> ```bash
> cd ~/minerva/hardware
> source .venv/bin/activate
> python main.py
> ```

### Device modes

The hardware client supports two modes, controlled by `WAKE_WORD_BASED` in `main.py`:

**Always-on mode** (`WAKE_WORD_BASED = False`, default):
```
[minerva] Always-on mode — starting clinical session automatically...
[minerva] Session active. Listening and streaming. Press Ctrl+C to stop.
```
The device starts a clinical session immediately on boot — no wake words needed.
This is the recommended mode for Pi Zero W, which cannot run the wake word ML models.

**Wake word mode** (`WAKE_WORD_BASED = True`):
```
[wake]    Detector started — listening for wake words.
[mic]     Reader started.
[player]  Audio player started.
[minerva] Ready. Listening for wake words...
```
Requires `openwakeword` and `onnxruntime` (Pi Zero 2W or better with 64-bit OS).

Say **"Minerva New Session"** → starts clinical session, streams audio + video to backend.
Say **"Minerva Capture Photo"** → camera captures and uploads photo as attachment.
Say **"Minerva End Session"** → ends session, Gemini generates SOAP note.
Say **"Minerva New Question"** → starts quick consult session, streams audio only.
Say **"Minerva End Question"** → ends quick consult, generates brief summary.

Press `Ctrl+C` to stop and end the session.

> **Note:** Sessions created from the hardware device appear in the web dashboard
> with a **Device** badge to distinguish them from web-created sessions.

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
| Bluetooth `power on` fails (`org.bluez.Error.Failed`) | Run `rfkill unblock bluetooth` then `sudo systemctl restart bluetooth` |
| Bluetooth speaker paired but no sound | Run `pactl unload-module module-bluetooth-discover && pactl load-module module-bluetooth-discover` |
| `pactl` says "No such entity" | Bluetooth device suspended; reload module (see above) or reconnect via `bluetoothctl` |
| PulseAudio won't start (`Daemon startup failed`) | Run `pulseaudio --kill && rm -f /run/user/1000/pulse/pid && pulseaudio --start` |

---

## Pi Zero W Optimizations (armv6l / single-core)

> These optimizations are specific to the **Pi Zero W** (original, not 2W). The Pi Zero W has a single-core ARMv6 CPU, 512 MB RAM, and no 64-bit support. If you are using a Pi Zero 2W or better, these steps are **not necessary** — the defaults will work fine.

### 1. Add swap space

The Pi Zero W has only 512 MB RAM. A swap file prevents out-of-memory kills during pip installs and session streaming.

```bash
sudo fallocate -l 1G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile

# Make permanent
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

### 2. Use `--system-site-packages` for the venv

Building numpy, scipy, etc. from source on armv6l will fail or take hours. Use apt-installed packages instead:

```bash
python3 -m venv --system-site-packages .venv
source .venv/bin/activate
pip install -r requirements.txt
```

This pulls in `numpy`, `picamera2`, and other heavy packages from the system rather than compiling them.

### 3. Use wired audio instead of Bluetooth

Bluetooth adds CPU overhead on single-core hardware. A USB audio adapter with wired speaker/earphone is more reliable and lighter on resources.

```
Pi Zero W
  └── micro-USB (data) ── USB OTG adapter ── USB hub
                                              ├── USB microphone
                                              └── USB audio adapter ── wired speaker/earphone
  └── micro-USB (PWR)  ── power supply
```

Skip Step 4b (Bluetooth setup) entirely if using wired audio.

After connecting, configure ALSA to use the USB audio device directly (bypasses PulseAudio):

```bash
# Check your device card numbers
arecord -l   # find USB mic card number
aplay -l     # find USB speaker card number

# Create ALSA config (adjust card numbers if different from 0)
cat > ~/.asoundrc << 'EOF'
pcm.!default {
    type asym
    playback.pcm "plughw:0,0"
    capture.pcm "plughw:0,0"
}
ctl.!default {
    type hw
    card 0
}
EOF
```

> If your mic and speaker are on different cards, use the appropriate card number for each
> (e.g. `capture.pcm "plughw:0,0"` and `playback.pcm "plughw:1,0"`).

### 4. Reduce camera resolution and framerate

Add these to your `~/minerva/hardware/.env`:

```bash
CAMERA_WIDTH=640
CAMERA_HEIGHT=480
CAMERA_JPEG_QUALITY=60
VIDEO_STREAM_FPS=0.2
```

This captures one frame every 5 seconds at 640x480 with 60% JPEG quality — dramatically reducing CPU and memory usage. The code already handles sub-1 fps values and drops frames automatically when the CPU can't keep up.

### 5. Disable unnecessary services

```bash
# Disable triggerhappy (keyboard shortcut daemon — useless headless)
sudo systemctl disable --now triggerhappy

# Disable Bluetooth if using wired audio
sudo systemctl disable --now bluetooth
sudo systemctl disable --now hciuart

# Disable Avahi/mDNS if not needed
sudo systemctl disable --now avahi-daemon
```

### 6. Disable WiFi power management

WiFi power saving causes latency spikes and dropped WebSocket connections:

```bash
sudo iw wlan0 set power_save off

# Make permanent — add to /etc/rc.local (before "exit 0"):
sudo nano /etc/rc.local
# Add: iw wlan0 set power_save off
```

### 7. Set CPU governor to performance

Prevents the CPU from clocking down during audio/video processing:

```bash
echo performance | sudo tee /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor

# Make permanent
sudo apt install -y cpufrequtils
echo 'GOVERNOR="performance"' | sudo tee /etc/default/cpufrequtils
sudo systemctl restart cpufrequtils
```

### 8. Reduce GPU memory split

The Pi Zero W shares its 512 MB between CPU and GPU. Since Minerva runs headless, give more to the CPU:

```bash
# Add to /boot/firmware/config.txt (or /boot/config.txt on Bullseye)
sudo nano /boot/firmware/config.txt
# Add: gpu_mem=16
sudo reboot
```

### 9. Always-on mode (required on Pi Zero W)

The Pi Zero W cannot run `onnxruntime` (no armv6l wheels exist). Set `WAKE_WORD_BASED = False` in `main.py` (this is the default). The device starts a clinical session automatically on boot.

---

## Hardware wiring summary

**Pi Zero 2W (Bluetooth speaker):**
```
Pi Zero 2W
  └── CSI port  ──────── Pi Camera Module v2 (ribbon cable)
  └── micro-USB (data) ── USB OTG adapter ── USB microphone
  └── micro-USB (PWR)  ── 5V/2A USB power bank
  └── Bluetooth ───────── Bluetooth speaker (A2DP)
```

**Pi Zero W (wired audio — recommended):**
```
Pi Zero W
  └── CSI port  ──────── Pi Camera Module v2 (ribbon cable)
  └── micro-USB (data) ── USB OTG adapter ── USB hub
                                              ├── USB microphone
                                              └── USB audio adapter ── wired speaker/earphone
  └── micro-USB (PWR)  ── 5V/2A USB power bank
```
