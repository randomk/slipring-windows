"""Windows 11 backends, exercised with fakes so they can run on Linux too."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest

from slipring import app, audio_win32, camera, control_win32, host, output_win32
from slipring.audio_win32 import Mixer, find_cable_input, find_device, find_input, resample
from slipring.camera import Camera, _device_id, _fit, _open_windows, _windows_backends
from slipring.config import SetupError
from slipring.control_win32 import AlreadyRunning, NotRunning, Server, send


DEVICES = [
    {"name": "Microphone Array", "max_input_channels": 2, "max_output_channels": 0, "default_samplerate": 48000},
    {"name": "Speakers", "max_input_channels": 0, "max_output_channels": 2, "default_samplerate": 48000},
    {"name": "CABLE Input (VB-Audio Virtual Cable)", "max_input_channels": 0, "max_output_channels": 2,
     "default_samplerate": 48000},
    {"name": "CABLE Output (VB-Audio Virtual Cable)", "max_input_channels": 2, "max_output_channels": 0,
     "default_samplerate": 48000},
]


def test_windows_paths_live_under_local_app_data(monkeypatch, tmp_path):
    monkeypatch.setattr(host, "WIN32", True)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "AppData" / "Local"))
    home = host.config_home()
    assert home == tmp_path / "AppData" / "Local" / "slipring"
    assert host.state_home() == home
    assert host.runtime_socket() == home / "control.json"
    assert host.default_camera() == "0"
    assert host.default_output() == "OBS Virtual Camera"
    assert host.label_python() == sys.executable


def test_windows_camera_hint_points_at_privacy_settings(monkeypatch):
    monkeypatch.setattr(host, "WIN32", True)
    monkeypatch.setattr(host, "DARWIN", False)
    text = host.camera_hint("0")
    assert "Privacy & security → Camera" in text


def test_cable_is_found_by_name():
    assert find_cable_input(DEVICES) == 2
    assert find_device(("microphone array",), inputs=True, devices_=DEVICES) == 0
    assert audio_win32.find_cable_output(DEVICES) == 3


def test_missing_cable_says_how_to_install_it():
    with pytest.raises(audio_win32.MicMissing, match="vb-audio.com/Cable"):
        find_cable_input(DEVICES[:2])


def test_named_microphone_must_exist_and_must_not_be_cable():
    assert find_input("Microphone Array", DEVICES) == 0
    with pytest.raises(audio_win32.MicMissing, match="not found"):
        find_input("Studio Mic", DEVICES)
    with pytest.raises(audio_win32.MicMissing, match="own source"):
        find_input("CABLE Output (VB-Audio Virtual Cable)", DEVICES)


def test_mixer_still_clips():
    mixer = Mixer()
    mixer.add(1, np.full(960, 0.8, np.float32))
    mixer.add(2, np.full(960, 0.8, np.float32))
    assert np.allclose(mixer.next_block(), 1.0)


def test_resample_keeps_a_block_when_rates_match():
    block = np.linspace(-0.5, 0.5, 480, dtype=np.float32)
    assert np.allclose(resample(block, 48000, 48000, 480), block)


def test_resample_converts_44100_to_48000_block():
    src = np.sin(np.linspace(0, 8, 441, dtype=np.float32))
    out = resample(src, 44100, 48000, 480)
    assert out.shape == (480,) and out.dtype == np.float32
    assert abs(out).max() > 0.5


def test_720p_frames_are_scaled_to_1080p():
    frame = np.zeros((720, 1280, 3), np.uint8)
    fitted = _fit(frame)
    assert fitted.shape == (1080, 1920, 3)
    assert _fit(np.zeros((1080, 1920, 3), np.uint8)).shape == (1080, 1920, 3)


def test_windows_camera_ids_become_indexes(monkeypatch):
    monkeypatch.setattr(camera, "WIN32", True)
    monkeypatch.setattr(camera, "DARWIN", False)
    assert _device_id("0") == 0
    assert _device_id("USB Camera") == "USB Camera"


def test_windows_backends_prefer_msmf_then_dshow():
    backends = _windows_backends()
    assert backends[0] == camera.cv2.CAP_MSMF
    assert camera.cv2.CAP_DSHOW in backends


class _Cap:
    def __init__(self, opened, frame=True):
        self._opened, self._frame, self.released = opened, frame, False

    def isOpened(self):
        return self._opened

    def set(self, *args):
        return True

    def read(self):
        if self._opened and self._frame:
            return True, np.zeros((720, 1280, 3), np.uint8)
        return False, None

    def release(self):
        self.released = True


def test_windows_open_falls_back_from_msmf_to_dshow(monkeypatch):
    tried = []

    def capture(ident, backend):
        tried.append(backend)
        return _Cap(opened=backend == camera.cv2.CAP_DSHOW)

    monkeypatch.setattr(camera.cv2, "VideoCapture", capture)
    cap = _open_windows("0")
    assert tried[0] == camera.cv2.CAP_MSMF and camera.cv2.CAP_DSHOW in tried
    assert cap.isOpened()


class _Frames:
    def read(self):
        return True, np.zeros((720, 1280, 3), np.uint8)

    def release(self):
        pass


def test_a_windows_camera_is_never_locked(monkeypatch, tmp_path, caplog):
    monkeypatch.setattr(camera, "WIN32", True)
    monkeypatch.setattr(camera, "DARWIN", False)
    cam = Camera("0", saved=tmp_path / "camera.json", opener=lambda device: _Frames())
    assert cam.lockable is False and cam.lock() is False
    frame, _ = cam.latest()
    assert frame.shape == (1080, 1920, 3)
    cam.close()
    assert not caplog.records  # no word about a missing v4l2-ctl


def test_windows_camera_start_does_not_ask_macos_for_permission(monkeypatch, tmp_path):
    asked = []
    monkeypatch.setattr(camera, "DARWIN", False)
    monkeypatch.setattr(camera, "WIN32", True)
    monkeypatch.setattr(camera, "authorize_camera", lambda device: asked.append(device))
    cam = Camera("0", saved=tmp_path / "camera.json", opener=lambda device: _Frames())
    cam.close()
    assert asked == []


class FakeCam:
    def __init__(self, **kwargs):
        self.kwargs, self.frames, self.closed = kwargs, [], False

    def send(self, frame):
        self.frames.append(frame)

    def close(self):
        self.closed = True


def test_obs_camera_receives_1080p_bgr(monkeypatch):
    created = {}

    class FakeModule:
        class PixelFormat:
            BGR = "BGR"

        @staticmethod
        def Camera(**kwargs):
            created["cam"] = FakeCam(**kwargs)
            return created["cam"]

    monkeypatch.setitem(__import__("sys").modules, "pyvirtualcam", FakeModule)
    cam = output_win32.VirtualCamera()
    picture = np.zeros((1080, 1920, 3), np.uint8)
    cam.send(picture)
    cam.close()
    assert created["cam"].kwargs["width"] == 1920 and created["cam"].kwargs["fmt"] == "BGR"
    assert created["cam"].frames[0].shape == (1080, 1920, 3) and created["cam"].closed
    with pytest.raises(ValueError, match="1920x1080"):
        output_win32.VirtualCamera().send(np.zeros((720, 1280, 3), np.uint8))


def test_obs_open_failure_names_windows_setup(monkeypatch):
    class FakeModule:
        class PixelFormat:
            BGR = "BGR"

        @staticmethod
        def Camera(**kwargs):
            raise RuntimeError("Device not found")

    monkeypatch.setitem(__import__("sys").modules, "pyvirtualcam", FakeModule)
    with pytest.raises(OSError, match="Start Virtual Camera") as e:
        output_win32.VirtualCamera()
    text = str(e.value)
    assert "Privacy & security → Camera" in text and "OBS Studio" in text


def test_missing_obs_is_explained_before_the_webcam_opens(monkeypatch, tmp_path):
    monkeypatch.setattr(app, "DARWIN", False)
    monkeypatch.setattr(app, "WIN32", True)
    monkeypatch.setattr(app, "_obs_windows", lambda: None)
    monkeypatch.setattr(app, "MODELS", tmp_path)
    for model in app.NEEDED:
        (tmp_path / model).touch()
    with pytest.raises(SetupError, match="setup-windows.md"):
        app._check()


@pytest.fixture
def endpoint(tmp_path):
    return tmp_path / "slipring" / "control.json"


@pytest.fixture
def server(endpoint):
    seen = []

    def toggle():
        seen.append("toggle")
        return {"ok": True, "message": ""}

    running = Server({"toggle": toggle, "status": lambda: {"ok": True, "state": "GONE"}}, endpoint)
    yield running, seen
    running.close()


def test_loopback_toggle_round_trip(server, endpoint):
    running, seen = server
    assert send("toggle", endpoint)["ok"] is True
    assert seen == ["toggle"]
    assert json.loads(endpoint.read_text())["host"] == "127.0.0.1"


def test_loopback_not_running_is_said_clearly(endpoint):
    with pytest.raises(NotRunning, match="slipring run"):
        send("toggle", endpoint)


def test_stale_control_file_is_replaced(endpoint):
    endpoint.parent.mkdir()
    endpoint.write_text(json.dumps({"host": "127.0.0.1", "port": 1, "token": "dead"}))
    with pytest.raises(NotRunning):
        send("status", endpoint)
    running = Server({"status": lambda: {"ok": True}}, endpoint)
    assert send("status", endpoint)["ok"]
    running.close()
    assert not endpoint.exists()


def test_second_windows_start_is_refused(server, endpoint):
    with pytest.raises(AlreadyRunning):
        Server({}, endpoint)
    assert send("status", endpoint)["ok"]


def test_wrong_token_does_not_run_the_command(server, endpoint):
    running, seen = server
    info = json.loads(endpoint.read_text())
    info["token"] = "nope"
    endpoint.write_text(json.dumps(info))
    answer = send("toggle", endpoint)
    assert answer["ok"] is False and seen == []


def test_close_removes_the_control_file(endpoint):
    running = Server({"status": lambda: {"ok": True}}, endpoint)
    running.close()
    assert not endpoint.exists()
    with pytest.raises(NotRunning):
        send("status", endpoint)


def test_windows_notify_does_not_need_notify_send(monkeypatch):
    started = []
    monkeypatch.setattr(host, "WIN32", True)
    monkeypatch.setattr(host, "DARWIN", False)
    monkeypatch.setattr(host.subprocess, "Popen", lambda *a, **k: started.append(a[0]))
    host.notify("Slipring", "Mic live.")
    assert started and started[0][0] == "powershell"


def test_matte_windows_providers_end_with_cpu(monkeypatch):
    from slipring import matte

    class FakeOrt:
        @staticmethod
        def get_available_providers():
            return ["DmlExecutionProvider", "CPUExecutionProvider"]

    monkeypatch.setattr(matte, "ort", FakeOrt)
    monkeypatch.setattr(matte.sys, "platform", "win32")
    assert matte._providers()[-1] == "CPUExecutionProvider"
    assert "DmlExecutionProvider" in matte._providers()
