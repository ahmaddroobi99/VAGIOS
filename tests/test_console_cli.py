"""``voice-os console [--port N] [--no-open] [--state DIR]`` (voice_os.console.cli): it parses, serves until told to
stop, opens the address only when asked (through a fake opener here: no browser starts), and says when its port is
taken. The state folder is a temporary one."""

from __future__ import annotations

import argparse
import socket
import threading
import urllib.request
from pathlib import Path

import pytest

from voice_os import __main__ as voice_main
from voice_os.console import cli
from tests.grants import with_grant


def test_the_arguments_parse() -> None:
    args = cli.parser().parse_args(["--port", "8123", "--no-open", "--state", "/tmp/somewhere"])
    assert (args.port, args.no_open, args.state) == (8123, True, Path("/tmp/somewhere"))
    defaults = cli.parser().parse_args([])
    assert (defaults.port, defaults.no_open, defaults.state) == (0, False, None)
    with pytest.raises(SystemExit):
        cli.parser().parse_args(["--port", "eighty"])


def test_voice_os_console_reaches_the_console(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    seen: list[argparse.Namespace] = []
    monkeypatch.setattr(voice_main.console_cli, "run", lambda args: seen.append(args) or 0)
    assert voice_main.main(["console", "--no-open", "--port", "0", "--state", str(tmp_path)]) == 0
    assert (seen[0].command, seen[0].no_open, seen[0].port, seen[0].state) == ("console", True, 0, tmp_path)


def _serve(args: argparse.Namespace, opener: cli.Opener) -> tuple[int, str]:
    """Run the console until it has answered one request, then stop it; (exit code, the address it printed)."""
    stop = threading.Event()
    printed: list[str] = []

    def watch(url: str) -> bool:
        printed.append(url)
        return opener(url)

    result: list[int] = []
    thread = threading.Thread(target=lambda: result.append(cli.run(args, opener=watch, stop=stop)))
    thread.start()
    try:
        for _ in range(200):
            if printed:
                break
            stop.wait(0.05)
        assert printed, "the console did not start"
        with urllib.request.urlopen(printed[0].split("?")[0] + "static/console.css", timeout=5) as response:
            assert response.status == 200
    finally:
        stop.set()
        thread.join(timeout=10)
    return result[0], printed[0]


def test_it_serves_and_opens_the_address_when_asked(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    opened: list[str] = []
    args = argparse.Namespace(port=0, no_open=False, state=tmp_path)
    code, url = _serve(args, lambda address: opened.append(address) or True)
    assert code == 0
    assert opened == [url]
    assert url.startswith("http://127.0.0.1:") and "/?t=" in url
    out = capsys.readouterr().out
    assert url in out and "Ctrl+C stops it." in out and "The console stopped." in out


def test_no_open_prints_the_address_and_opens_nothing(tmp_path: Path, capsys: pytest.CaptureFixture[str],
                                                      monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []
    monkeypatch.setattr(cli.subprocess, "Popen", lambda *a, **k: calls.append("popen"))
    stop = threading.Event()
    stop.set()
    assert cli.run(argparse.Namespace(port=0, no_open=True, state=tmp_path), stop=stop) == 0
    assert calls == []
    assert "http://127.0.0.1:" in capsys.readouterr().out


def test_a_browser_that_does_not_open_is_said(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    stop = threading.Event()
    stop.set()
    assert cli.run(argparse.Namespace(port=0, no_open=False, state=tmp_path), opener=lambda _url: False, stop=stop) == 0
    assert "The browser did not open" in capsys.readouterr().out


def test_a_taken_port_is_said_and_nothing_serves(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    with socket.socket() as taken:
        taken.bind(("127.0.0.1", 0))
        taken.listen()
        port = taken.getsockname()[1]
        assert cli.run(argparse.Namespace(port=port, no_open=True, state=tmp_path)) == 1
    assert f"could not listen on 127.0.0.1:{port}" in capsys.readouterr().err
    assert cli.run(argparse.Namespace(port=70000, no_open=True, state=tmp_path)) == 2


@with_grant("spawn")
def test_the_opener_uses_xdg_open_then_firefox(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    started: list[list[str]] = []
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path))
    monkeypatch.setattr(cli.shutil, "which", lambda name: f"/usr/bin/{name}" if name == "firefox" else None)
    monkeypatch.setattr(cli.subprocess, "Popen", lambda command, **_kw: started.append(command))
    assert cli.open_in_browser("http://127.0.0.1:1/?t=secret-token") is True
    assert len(started) == 1 and started[0][0] == "/usr/bin/firefox"
    # Review of fb898c3: the browser gets a private launch file, never the address with the token.
    assert all("secret-token" not in part for part in started[0])
    launch = Path(started[0][1].removeprefix("file://"))
    assert launch.parent == tmp_path and launch.stat().st_mode & 0o777 == 0o600
    assert "http://127.0.0.1:1/?t=secret-token" in launch.read_text(encoding="utf-8")
    monkeypatch.setattr(cli.shutil, "which", lambda _name: None)
    assert cli.open_in_browser("http://127.0.0.1:1/") is False


def test_a_launch_file_escapes_the_address_and_goes_away(tmp_path: Path) -> None:
    import time

    path = cli.launch_file('http://127.0.0.1:1/?t=a"><script>x</script>', tmp_path, seconds=0.05)
    text = path.read_text(encoding="utf-8")
    assert "<script>x" not in text and "&quot;&gt;&lt;script&gt;" in text
    deadline = time.monotonic() + 5
    while path.exists() and time.monotonic() < deadline:
        time.sleep(0.02)
    assert not path.exists()
