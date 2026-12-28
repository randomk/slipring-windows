# Slipring for Windows 11

**Teleport out of your video calls.** Touch two fingers to your forehead, hold for 0.4 seconds, and you vanish in a flash.
Your chair is empty, but everyone can still hear you. Do it again to come back.

[![Someone in a Google Meet call touches two fingers to their forehead, turns into a white flash and is gone, then comes back the same way](docs/media/slipring-demo.webp)](docs/media/slipring-demo.mp4)

*Recorded live in Google Meet. [Watch the full clip with sound](docs/media/slipring-demo.mp4) (24 seconds, with bright flashes).*

This repository is the **Windows 11 edition** of [Slipring](https://github.com/randomk/slipring). Slipring sits between your webcam and Google Meet, Zoom or Teams as a virtual camera and microphone. Everything runs on your own computer, unless you choose to have the [empty room drawn by AI](#the-empty-room-without-leaving-your-chair).

- **Gesture or hotkey** to vanish and appear
- **Your outline, not a box:** a body-shaped flash, tracked live
- **Your voice stays live** while you are gone, and a label on your own screen keeps reminding you
- **Works in OBS too**, for recording

## Will it work for me?

| Needed | Windows 11 |
|---|---|
| System | Windows 11, x86_64 first; ARM64 where the Python wheels and OpenGL driver allow it |
| Graphics | A GPU with OpenGL 3.3. The processor can run the outline model, more slowly |
| Camera | Built-in or USB webcam; 720p is scaled to 1080p |
| Virtual camera | **OBS Virtual Camera** (install OBS once) |
| Virtual mic | **VB-Audio Virtual Cable** (`CABLE Output` in the call) |
| Headphones | Yes, otherwise the call hears the sounds twice |
| On-screen label | A small always-on-top label |

Linux and MacBook setups live in the original [randomk/slipring](https://github.com/randomk/slipring) repository. This fork keeps those paths working, and treats Windows 11 as the primary target.

## Install on Windows 11

The recommended path is the PowerShell installer. It is safe to run again.

    git clone https://github.com/randomk/slipring-windows && cd slipring-windows
    powershell -ExecutionPolicy Bypass -File .\scripts\install-windows.ps1

The script installs anything that is missing: `uv`, Git, FFmpeg, OBS Studio, VB-Cable when winget has it, and Slipring's Python packages. After it finishes:

1. Allow **Camera** and **Microphone** for desktop apps in **Settings → Privacy & security**.
2. Open OBS, click **Start Virtual Camera**, then **Stop Virtual Camera**, and quit OBS.
3. Test with `uv run python tools/test_card.py 20`, then run `uv run slipring run`.
4. In Meet, Zoom or Teams, choose camera **OBS Virtual Camera**, mic **CABLE Output**, and your headphones as speaker.

Restart Windows if VB-Cable was just installed. Full detail is in [docs/setup-windows.md](docs/setup-windows.md).

## Before a meeting (about a minute)
1. Set your lights and chair. Turn off any tracking the camera does itself. Put your headphones on.
2. Close whatever is using the webcam, then run `uv run slipring run`.
3. Sit still while the camera settles, step out when told, and come back after the beep. The label on your screen leads you
   through this. The gesture works from the beep on.
4. In the call choose the virtual camera and mic, and **your headphones as speaker**. Never pick a speaker with
   CABLE, Slipring or BlackHole in its name: the call would hear itself. If the camera is not listed, reload the page.

| | Windows 11 |
|---|---|
| Camera in the call | **OBS Virtual Camera** |
| Microphone in the call | **CABLE Output** |

You start invisible. **Your mic is live the whole time.**

## The empty room without leaving your chair
Slipring needs a picture of the room without you. Normally you step out for a moment. An image model can draw it instead:

1. Get a key at [openrouter.ai](https://openrouter.ai) and give it a small credit limit. Each start costs about US$ 0.06.
2. In PowerShell, set the key for this session, or store it in your user environment:

       $env:OPENROUTER_API_KEY = "your-key"

3. In `%LOCALAPPDATA%\slipring\config.toml`, set `room = "ai"`. Then start Slipring and stay seated for about 20 seconds.

**What is sent:** one picture of your room, with you cut out of it before it leaves the computer. Nothing is sent after that, and
never any sound. With the default model it goes to a provider that does not keep it.
**What you get:** your real room, except for the part that was behind you. That part is invented: believable, but not what is there.
If it does not work, you are asked to step out as usual. `slipring retake` draws a new one, and costs the same again. On a laptop
you need one whenever the lid has been moved: the camera then sees the room from another angle.

## Controls
| | |
|---|---|
| Tips of index and middle finger together at the forehead or temple, the others folded, held 0.4 s. Either hand | Vanish or appear |
| `slipring toggle` | The same, even if the gesture is not seen |
| `slipring retake` | New room photo; 30 seconds to step out, or none with `room = "ai"` |
| `slipring mute` | Mute or unmute your voice; the effects are still heard |
| `slipring status` | What is happening now |
| `slipring quit`, Ctrl+C | Stop |

`toggle`, `retake` and `mute` make good hotkeys. The label shows on your own screens; sharing a whole screen shows it to others.

On Windows 11, bind those commands in PowerToys or AutoHotkey. See [docs/setup-windows.md](docs/setup-windows.md).

## If something goes wrong
- **The gesture does nothing:** the label says **GESTURE SEEN, KEEP HOLDING** as soon as it sees you do it. If it never does, get
  your face and the whole hand into the picture, keep the thumb off the two fingers, and turn on a light. If it goes away
  again, hold a little longer. `slipring toggle` always works.
- **Slipring stops during a call:** choose your real camera and mic, or run `uv run slipring run` again. On Windows the virtual mic stops with Slipring.
- **No beep after stepping out:** after 12 seconds, the terminal and the label say what is in the way and where in the picture:
  something shaped like a person, or something moving. An empty chair that looks like a person only delays the beep by a few seconds.
- **The camera will not open:** close Camera, Zoom, Teams and Meet. Allow desktop apps in Settings → Privacy & security → Camera.
- **You moved something, or the light changed a lot:** take a new room photo.
- **OBS Virtual Camera missing:** open OBS, start and stop the virtual camera once, then reload the call.
- **CABLE Output missing:** restart Windows after installing VB-Cable.

## Settings
`%LOCALAPPDATA%\slipring\config.toml`: sounds, hold time, where the label sits, camera, mic and where the empty room comes from. The mic is your default one unless you
name another. Any audio file you have the rights to can be a sound. Test a new one in a real call first
(`uv run python tools/ping_test.py pings`): Meet's noise cancellation removes sounds that are unlike speech.

`camera = "0"` is the first webcam. `uv run python tools/list_devices.py` prints the others.

## How it works
MediaPipe finds the face and hand, Robust Video Matting cuts out the person, a small shader draws the flash, and a photo of the
empty room takes over. While you are gone, live camera pictures are never
sent. If the drawing fails, the call sees the empty room.

The [design](docs/superpowers/specs/2026-12-23-slipring-design.md), [plan](docs/superpowers/plans/2026-12-23-slipring.md) and
[measurements](docs/proofs.md) are all here. Tests: `uv run pytest -q -n 4`. Built with [Claude Code](https://claude.com/claude-code).

## Other systems
This Windows 11 fork still contains the Linux and MacBook backends from the original project. Linux setup is in [docs/setup.md](docs/setup.md). MacBook setup is in [docs/setup-macos.md](docs/setup-macos.md).

## Licence
Slipring is free software under the [GNU General Public License, version 3 or later](LICENSE): use it, change it and share it. If
you pass on a version, changed or not, it must come with its source under the same licence. It comes with no warranty.

Not included in this repository, and under their own terms:
- [Robust Video Matting](https://github.com/PeterL1n/RobustVideoMatting) model, GPL-3.0, downloaded by `fetch_models.py`
- [MediaPipe](https://github.com/google-ai-edge/mediapipe) and its hand and face models, Apache-2.0
- NVIDIA's CUDA libraries, proprietary, installed by `uv sync` on Linux
- [OBS Studio](https://obsproject.com) and [VB-Audio Virtual Cable](https://vb-audio.com/Cable/), installed separately on Windows 11
- [OBS Studio](https://obsproject.com) and [BlackHole](https://existential.audio/blackhole/), installed separately on a Mac
