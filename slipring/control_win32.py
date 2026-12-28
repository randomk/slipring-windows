"""One JSON line each way over loopback TCP, so PowerShell and CMD hotkeys can reach the running program.

Windows has no Unix sockets that PowerShell can rely on. Slipring listens on 127.0.0.1 and writes the port
and a token to %LOCALAPPDATA%\\slipring\\control.json. Only a client that read that file can send a command.
"""
import json
import logging
import secrets
import socket
import threading
from pathlib import Path

from .host import runtime_socket

SOCKET = runtime_socket()
HOST = "127.0.0.1"
log = logging.getLogger(__name__)


class NotRunning(RuntimeError):
    def __init__(self):
        super().__init__("Slipring is not running. Start it with: slipring run")


class AlreadyRunning(RuntimeError):
    def __init__(self):
        super().__init__("Slipring is already running. Stop it with: slipring quit")


def _read(path: Path) -> dict:
    try:
        given = json.loads(path.read_text())
        return {"port": int(given["port"]), "token": str(given["token"])}
    except (OSError, ValueError, KeyError, TypeError):
        raise NotRunning from None


def send(command: str, path: Path = SOCKET) -> dict:
    info = _read(path)
    try:
        with socket.create_connection((HOST, info["port"]), timeout=5) as s:
            s.settimeout(5)
            s.sendall(json.dumps({"command": command, "token": info["token"]}).encode() + b"\n")
            line = s.makefile().readline()
    except OSError:
        raise NotRunning from None
    if not line:
        raise NotRunning
    return json.loads(line)


class Server:
    """Answers commands on its own thread. commands maps a name to a function that returns the answer."""

    def __init__(self, commands: dict, path: Path = SOCKET):
        self._commands, self._path = commands, Path(path)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        if self._path.exists():
            try:
                send("status", self._path)
                raise AlreadyRunning
            except NotRunning:
                self._path.unlink(missing_ok=True)
        self._token = secrets.token_hex(16)
        self._socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._socket.bind((HOST, 0))
        self._socket.listen()
        self._socket.settimeout(0.5)
        port = self._socket.getsockname()[1]
        tmp = self._path.with_suffix(".part")
        tmp.write_text(json.dumps({"host": HOST, "port": port, "token": self._token}))
        tmp.replace(self._path)
        self._closed = threading.Event()
        self._thread = threading.Thread(target=self._serve, daemon=True)
        self._thread.start()

    def _serve(self):
        while not self._closed.is_set():
            try:
                connection, addr = self._socket.accept()
            except TimeoutError:
                continue
            except OSError:
                return
            if addr[0] not in (HOST, "::1"):
                connection.close()
                continue
            with connection:
                connection.settimeout(2)
                try:
                    line = connection.makefile("rb").readline(4096)
                    if line:
                        connection.sendall(json.dumps(self._answer(line)).encode() + b"\n")
                except OSError:
                    pass

    def _answer(self, line):
        try:
            given = json.loads(line)
            if given.get("token") != self._token:
                return {"ok": False, "message": "Unknown command. Known: " + ", ".join(self._commands)}
            command = given["command"]
            act = self._commands[command]
        except (ValueError, KeyError, TypeError):
            return {"ok": False, "message": f"Unknown command. Known: {', '.join(self._commands)}"}
        try:
            return act()
        except Exception as e:
            log.exception("The %s command failed", command)
            return {"ok": False, "message": f"{command} failed: {e}"}

    def close(self):
        self._closed.set()
        try:
            self._socket.close()
        except OSError:
            pass
        self._thread.join(timeout=3)
        self._path.unlink(missing_ok=True)
