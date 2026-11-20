"""Voice: "open the console" (voice_os.console.pack, embed). The phrases reach the pack capability at tier 1 with its
contract; the step starts the console on a thread over a temporary state folder, hands the address to a fake opener
(no browser starts) and verifies by reading the console's health route back. The reply never holds the token."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from voice_os import packs
from voice_os.console import embed
from voice_os.console import pack as console_pack
from voice_os.registry import CAPABILITIES, tier_for


@pytest.fixture
def opened(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[list[str]]:
    urls: list[str] = []
    monkeypatch.setattr(console_pack, "STATE", tmp_path)
    monkeypatch.setattr(console_pack, "_opener", lambda url: urls.append(url) or True)
    yield urls
    embed.stop()


def test_the_phrases_reach_open_console_at_tier_one() -> None:
    from voice_os.controls import control_command
    from voice_os.parse import command_phrases

    grammar = set(command_phrases())
    for phrase in console_pack.PHRASES:
        assert phrase in grammar
        found = control_command(phrase)
        assert found is not None, phrase
        assert (found.capability, found.arguments) == ("open_console", {})
    assert console_pack.match("open the consoles") is None
    assert tier_for("open_console", {}, CAPABILITIES) == 1
    assert "voice_os.console.pack" in packs.MODULES


def test_its_contract() -> None:
    capability = CAPABILITIES["open_console"]
    assert capability is console_pack.PACK.capabilities[0]
    assert (capability.tier, capability.idempotent, capability.retry_limit) == (1, False, 0)
    assert (capability.verify_level, capability.method, capability.target_kind) == ("effect", "subprocess", "none")
    assert capability.valid is not None and capability.valid({}) and not capability.valid({"url": "x"})


def test_it_starts_the_console_opens_the_page_and_verifies_by_reading_back(opened: list[str]) -> None:
    said = console_pack.run_open_console({}, None)
    server = embed.running()
    assert server is not None
    assert said == f"The console is open in your browser, at port {server.port} on this computer. It only reads."
    assert server.token not in said
    assert opened == [server.url]
    assert console_pack.verify_open_console({}, None, said) == (
        True, f"console answering on 127.0.0.1:{server.port}; page handed to the browser")
    # Said again: the same console, another tab.
    assert console_pack.run_open_console({}, None) == said
    assert embed.running() is server and opened == [server.url, server.url]


def test_a_browser_that_does_not_open_is_not_verified(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(console_pack, "STATE", tmp_path)
    monkeypatch.setattr(console_pack, "_opener", lambda _url: False)
    try:
        said = console_pack.run_open_console({}, None)
        assert said.startswith("The console is running on this computer at port")
        verified, evidence = console_pack.verify_open_console({}, None, said)
        assert not verified and evidence.endswith("the browser did not open")
    finally:
        embed.stop()


def test_a_console_that_is_not_running_is_not_verified(opened: list[str]) -> None:
    embed.stop()
    assert console_pack.verify_open_console({}, None, "The console is open in your browser") == (
        False, "console not running")
