# Windows 11 setup

These steps are for Windows 11 on x86_64. ARM64 PCs can install the same Python packages where wheels exist; the flash needs a working OpenGL driver. Linux stays on [setup.md](setup.md). A MacBook stays on [setup-macos.md](setup-macos.md).

Slipring on Windows 11 uses:

- the built-in webcam, or another camera Windows already knows
- **OBS Virtual Camera** so Google Meet, Zoom and Teams can see the processed picture
- **VB-Audio Virtual Cable** so the call can hear your voice plus the vanish and arrive sounds

## 1. One-command install

From a clone of this repository, in PowerShell:

    powershell -ExecutionPolicy Bypass -File .\scripts\install-windows.ps1

The script checks that it is running on Windows 11, then installs anything that is missing: `uv`, Git, FFmpeg, OBS Studio, VB-Cable when winget has it, Python 3.12, the Python packages, the tracking models and the default settings. It finishes with a short doctor check.

Run it again whenever you want to repair or update the install.

If you prefer to install the pieces yourself:

    winget install --id astral-sh.uv --exact
    winget install --id Git.Git --exact
    winget install --id Gyan.FFmpeg --exact
    winget install --id OBSProject.OBSStudio --exact
    uv sync
    uv run python tools/fetch_models.py
    uv run python -m slipring.config

VB-Cable is donationware. If winget cannot install it, download the Windows package from [vb-audio.com/Cable](https://vb-audio.com/Cable/), extract it, run the setup program as Administrator, and restart Windows.

## 2. One-time OBS, cable and privacy setup

1. Open **Settings → Privacy & security → Camera** and allow camera access, including desktop apps.
2. Open **Settings → Privacy & security → Microphone** and allow microphone access, including desktop apps.
3. Open **OBS**. Click **Start Virtual Camera**, then **Stop Virtual Camera**. This registers **OBS Virtual Camera**.
4. Quit OBS. Slipring talks to the virtual camera directly; OBS does not need to stay open.
5. After VB-Cable is installed, restart Windows. In **Settings → System → Sound**, leave your real microphone and headphones as the defaults. Do not set CABLE Input as the default speaker.

Use Google Meet in **Chrome**, or the Zoom and Teams desktop apps. Pick the virtual devices inside the call, not only in Windows Settings.

## 3. After the installer

If `slipring` is not found, add `%USERPROFILE%\.local\bin` to your PATH, or run `uv run slipring …` from this folder.

List cameras and microphones:

    uv run python tools/list_devices.py

The first camera is usually index `0`. Leave `camera = "0"` in `%LOCALAPPDATA%\slipring\config.toml` unless you want another camera. Leave `mic = ""` to use the default microphone, or set it to a name from that list.

## 4. Check the virtual camera

    uv run python tools/test_card.py 20

In Chrome, open Meet, start a test call, and choose camera **OBS Virtual Camera**. You should see a moving test card. Then:

    uv run python tools/ping_test.py pings

Choose mic **CABLE Output** and speakers **your headphones**. You should hear the vanish and arrive sounds. If Meet's noise cancellation eats them, try another sound you have the rights to.

## 5. Run before a meeting

    uv run slipring run

Sit still, step out when asked, and come back after the beep. Then in Meet, Zoom or Teams:

| Call setting | Choose |
|---|---|
| Camera | OBS Virtual Camera |
| Microphone | CABLE Output |
| Speaker | your headphones |

Never choose CABLE Input as the speaker.

You start invisible. Your mic is live the whole time.

## Hotkeys

The gesture still works. For keys, bind these commands in PowerToys Keyboard Manager, AutoHotkey, or any launcher. Use full paths.

    %USERPROFILE%\.local\bin\slipring.cmd toggle
    %USERPROFILE%\.local\bin\slipring.cmd retake
    %USERPROFILE%\.local\bin\slipring.cmd mute

A PowerToys recipe: create a shortcut that runs one of those commands, then give it a keyboard shortcut.

`slipring toggle`, `slipring mute` and the other commands talk to the running program over `127.0.0.1`. The port and a token live in `%LOCALAPPDATA%\slipring\control.json` while Slipring is running.

## If something goes wrong

- **Camera permission:** Settings → Privacy & security → Camera. Allow desktop apps, then start Slipring again. Close Camera, Zoom, Teams and Meet if they already have the webcam.
- **The gesture does nothing:** watch the label in the corner of your screen. Until the beep it says what Slipring is waiting for; after that it says **GESTURE SEEN, KEEP HOLDING** as soon as it sees the gesture. See the README for what helps.
- **OBS Virtual Camera missing:** open OBS, start and stop the virtual camera once, then reload Meet. If it is still missing, restart Windows.
- **CABLE Output missing:** restart after installing VB-Cable, then look for **CABLE Output** under Settings → System → Sound → Input.
- **The call cannot hear you after quitting:** on Windows the virtual mic stops with Slipring. Choose your real microphone in the call, or run `slipring run` again.
- **720p camera:** Slipring scales the picture to 1080p. The effect still runs at 1080p.
- **The label is tiny or behind the call:** start Slipring from a normal desktop session, not a remote window with a different scale. The overlay asks Windows for per-monitor DPI.
- **ARM64 PC:** MediaPipe, ONNX Runtime and OpenCV publish Windows ARM64 wheels. If `uv sync` tries to build ModernGL from source, use an x86_64 PC or install a compiler toolchain.

## Removing the Windows extras

    winget uninstall --id OBSProject.OBSStudio --exact

Uninstall VB-Cable from its own setup program, then restart. OBS and VB-Cable can stay installed; they do nothing until an app uses them.
