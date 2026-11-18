"""Apps plug into the console (voice_os.console.apps): fake app modules written under tmp_path are loaded, checked and
listed; one that fails to import, or defines its names wrongly, is listed as unavailable with the reason and never
stops the others."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pytest

from voice_os.console.apps import APPS, find, load_apps

GOOD = '''
from pathlib import Path

NAME = "{name}"
TITLE = "  Fake {name}  "
STATIC = Path(__file__).parent / "{name}_static"


def projects(query):
    return 200, "application/json", b"[]"


ROUTES = {{"projects": projects, "design/svg": projects}}
'''


@pytest.fixture
def apps_folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    folder = tmp_path / "apps"
    folder.mkdir()
    monkeypatch.syspath_prepend(str(folder))
    yield folder
    for name in [module for module in sys.modules if module.startswith("consolefake_")]:
        del sys.modules[name]


def _write(folder: Path, module: str, text: str) -> str:
    (folder / f"{module}.py").write_text(text, encoding="utf-8")
    importlib.invalidate_caches()
    return module


def _good(folder: Path, module: str, name: str) -> str:
    (folder / f"{name}_static").mkdir()
    (folder / f"{name}_static" / "index.html").write_text("<!doctype html>", encoding="utf-8")
    return _write(folder, module, GOOD.format(name=name))


def test_the_console_names_studio_and_theater() -> None:
    assert APPS == ("voice_os.studio.web", "voice_os.theater.web")


def test_a_good_app_is_loaded_with_its_routes(apps_folder: Path) -> None:
    module = _good(apps_folder, "consolefake_good", "studio")
    (app,) = load_apps((module,))
    assert app.available and app.error == ""
    assert (app.name, app.title) == ("studio", "Fake studio")
    assert app.static == (apps_folder / "studio_static").resolve()
    assert sorted(app.routes) == ["design/svg", "projects"]
    assert app.routes["projects"]({}) == (200, "application/json", b"[]")
    assert app.describe() == {"module": module, "name": "studio", "title": "Fake studio", "available": True,
                              "error": "", "routes": ["design/svg", "projects"], "has_page": True}
    assert find((app,), "studio") is app and find((app,), "theater") is None


def test_a_missing_or_failing_module_is_unavailable_and_the_rest_load(apps_folder: Path) -> None:
    broken = _write(apps_folder, "consolefake_broken", "raise RuntimeError('studio could not start')\n")
    syntax = _write(apps_folder, "consolefake_syntax", "def (:\n")
    exits = _write(apps_folder, "consolefake_exits", "import sys\nsys.exit(3)\n")
    good = _good(apps_folder, "consolefake_theater", "theater")
    apps = load_apps(("voice_os.no_such_app.web", broken, syntax, exits, good))
    assert [app.available for app in apps] == [False, False, False, False, True]
    assert apps[0].name == "no_such_app" and "ModuleNotFoundError" in apps[0].error
    assert apps[1].error == "RuntimeError: studio could not start"
    assert apps[2].error.startswith("SyntaxError")
    assert apps[3].error.startswith("SystemExit")
    assert apps[4].name == "theater"
    assert find(apps, "no_such_app") is None
    assert apps[1].describe()["routes"] == [] and apps[1].describe()["has_page"] is False


@pytest.mark.parametrize(("text", "problem"), [
    ("TITLE = 'x'\nROUTES = {}\n", "NAME must be"),
    ("NAME = 'Bad Name'\nTITLE = 'x'\nROUTES = {}\n", "NAME must be"),
    ("NAME = '../x'\nTITLE = 'x'\nROUTES = {}\n", "NAME must be"),
    ("NAME = 'live'\nTITLE = 'x'\nROUTES = {}\n", "is taken"),
    ("NAME = 'api'\nTITLE = 'x'\nROUTES = {}\n", "is taken"),
    ("NAME = 'ok'\nTITLE = ''\nROUTES = {}\n", "TITLE must be"),
    ("NAME = 'ok'\nTITLE = 'x'\nSTATIC = '/tmp'\nROUTES = {}\n", "STATIC must be"),
    ("from pathlib import Path\nNAME = 'ok'\nTITLE = 'x'\nSTATIC = Path('/no/such/folder')\nROUTES = {}\n", "STATIC must be"),
    ("NAME = 'ok'\nTITLE = 'x'\n", "ROUTES must be"),
    ("NAME = 'ok'\nTITLE = 'x'\nROUTES = {'../up': print}\n", "is not a path"),
    ("NAME = 'ok'\nTITLE = 'x'\nROUTES = {'a//b': print}\n", "is not a path"),
    ("NAME = 'ok'\nTITLE = 'x'\nROUTES = {'run': 'not callable'}\n", "cannot be called"),
])
def test_an_app_that_defines_its_names_wrongly_is_unavailable(apps_folder: Path, text: str, problem: str) -> None:
    module = _write(apps_folder, f"consolefake_bad_{abs(hash(text))}", text)
    (app,) = load_apps((module,))
    assert not app.available
    assert problem in app.error


def test_two_apps_cannot_take_one_name(apps_folder: Path) -> None:
    first = _good(apps_folder, "consolefake_one", "studio")
    second = _write(apps_folder, "consolefake_two", "NAME = 'studio'\nTITLE = 'again'\nROUTES = {}\n")
    apps = load_apps((first, second))
    assert apps[0].available and not apps[1].available
    assert "is taken" in apps[1].error


def test_an_app_without_a_page_serves_only_routes(apps_folder: Path) -> None:
    module = _write(apps_folder, "consolefake_api", "NAME = 'api-only'\nTITLE = 'API'\nROUTES = {}\n")
    (app,) = load_apps((module,))
    assert app.available and app.static is None and app.describe()["has_page"] is False


def test_an_app_builds_its_routes_over_the_consoles_state_folder(apps_folder: Path, tmp_path: Path) -> None:
    module = _write(apps_folder, "consolefake_stateful", '''
from pathlib import Path

NAME = "stateful"
TITLE = "Stateful"
STATIC = None


def routes_for(state):
    def where(_query):
        return 200, "text/plain", str(state).encode()
    return {"where": where}


ROUTES = routes_for(Path("/nowhere"))
''')
    (default,) = load_apps((module,))
    assert default.routes["where"]({})[2] == b"/nowhere"
    (bound,) = load_apps((module,), tmp_path / "state")
    assert bound.available and bound.routes["where"]({})[2] == str(tmp_path / "state").encode()


def test_an_app_whose_routes_for_fails_is_unavailable(apps_folder: Path, tmp_path: Path) -> None:
    module = _write(apps_folder, "consolefake_broken_state", '''
NAME = "brokenstate"
TITLE = "Broken"
ROUTES = {}


def routes_for(state):
    raise RuntimeError("no state")
''')
    (app,) = load_apps((module,), tmp_path)
    assert not app.available and "routes_for failed: RuntimeError: no state" in app.error


def test_the_real_apps_read_the_consoles_state_folder(tmp_path: Path) -> None:
    from voice_os.console.apps import APPS

    apps = load_apps(APPS, tmp_path)
    assert all(app.available for app in apps), [app.error for app in apps]
    theater = find(apps, "theater")
    assert theater is not None
    status, _kind, body = theater.routes["memories"]({})
    assert status == 200 and b"memories" in body
    studio = find(apps, "studio")
    assert studio is not None and studio.routes["projects"]({})[0] == 200


def test_the_console_and_its_apps_share_one_token_key_and_keep_it_out_of_links() -> None:
    # Review of fb898c3: the Theater kept the token under a key of its own, so opened from the console's navigation
    # every call got 401; the Studio put the token back into its links and its address bar.
    root = Path(__file__).resolve().parents[1] / "src" / "voice_os"
    pages = {"console": root / "console" / "static" / "console.js", "studio": root / "studio" / "static" / "studio.js",
             "theater": root / "theater" / "static" / "player.js"}
    for name, path in pages.items():
        text = path.read_text(encoding="utf-8")
        assert '"voice-os-console-token"' in text, f"{name} must keep the token under the console's key"
        assert "replaceState" in text, f"{name} must take ?t= out of the address bar"
        for leak in ('set("t"', "?t=\" +", "'?t=' +", '"/?t="'):
            assert leak not in text, f"{name} writes the token into a link: {leak}"
