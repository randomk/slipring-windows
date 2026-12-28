"""Small helpers that differ between Linux, a MacBook and Windows 11."""
import json
import os
import platform
import subprocess
import sys
from pathlib import Path

DARWIN = sys.platform == "darwin"
WIN32 = sys.platform == "win32"
INTEL_MAC = DARWIN and platform.machine() == "x86_64"


def default_camera() -> str:
    """OpenCV camera id: 0 on a Mac or Windows, /dev/video0 on Linux."""
    return "0" if DARWIN or WIN32 else "/dev/video0"


def default_output() -> str:
    """Virtual camera path on Linux. On a Mac or Windows the OBS camera is opened by name, not by path."""
    return "OBS Virtual Camera" if DARWIN or WIN32 else "/dev/video43"


def config_home() -> Path:
    if WIN32:
        base = os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local")
        return Path(base) / "slipring"
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "slipring"


def state_home() -> Path:
    """Where leftover camera settings are stored. Windows keeps them with the rest of Slipring's files."""
    if WIN32:
        return config_home()
    if DARWIN:
        return Path.home() / "Library/Caches/slipring"
    return Path.home() / ".local/state/slipring"


def runtime_socket() -> Path:
    """Unix socket used by hotkeys. On Windows this is the loopback control file instead.

    macOS has no XDG_RUNTIME_DIR, and AF_UNIX paths must stay short.
    """
    if WIN32:
        return config_home() / "control.json"
    if runtime := os.environ.get("XDG_RUNTIME_DIR"):
        return Path(runtime) / "slipring/control.sock"
    if DARWIN:
        return Path.home() / "Library/Caches/slipring/control.sock"
    return Path(f"/run/user/{os.getuid()}") / "slipring/control.sock"


def notify(title: str, text: str):
    """Desktop notice for a hotkey press, when there is no terminal and no label."""
    if DARWIN:
        script = f"display notification {json.dumps(text)} with title {json.dumps(title)}"
        subprocess.run(["osascript", "-e", script], check=False)
        return
    if WIN32:
        toast = (
            "[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] > $null; "
            "$template = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent("
            "[Windows.UI.Notifications.ToastTemplateType]::ToastText02); "
            f"$template.GetElementsByTagName('text').Item(0).AppendChild($template.CreateTextNode({json.dumps(title)})) > $null; "
            f"$template.GetElementsByTagName('text').Item(1).AppendChild($template.CreateTextNode({json.dumps(text)})) > $null; "
            "$toast = [Windows.UI.Notifications.ToastNotification]::new($template); "
            "[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('Slipring').Show($toast)"
        )
        subprocess.Popen(["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", toast],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return
    subprocess.run(["notify-send", title, text], check=False)


def label_python() -> str:
    """GTK lives in the system Python on Linux. On a Mac or Windows the overlay uses this interpreter's Tk."""
    return sys.executable if DARWIN or WIN32 else "/usr/bin/python3"


def camera_hint(device: str) -> str:
    if DARWIN:
        return (f"No picture from camera {device}. Is the camera awake? Grant Camera access in "
                "System Settings → Privacy & Security → Camera, then start Slipring again. "
                "If macOS never asked, start Slipring from Terminal so the permission prompt can appear.")
    if WIN32:
        return (f"No picture from camera {device}. Close Camera, Zoom, Teams, Meet and any other app using it. "
                "Allow Camera for desktop apps in Settings → Privacy & security → Camera, then start Slipring again.")
    return f"No picture from {device}. Is the camera plugged in and awake?"
