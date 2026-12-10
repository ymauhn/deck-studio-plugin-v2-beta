"""Conexão (docs/DISTRIBUICAO.md): finding the Claude Code the person installed, what it says about itself, and the
choice between its own sign-in and an API key from the environment."""
import asyncio
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import pytest

from deck_studio.features import connection
from tests.helpers.fake_claude import LOGGED_OUT, make_fake_claude, variables_seen

NAME = "claude.exe" if sys.platform == "win32" else "claude"
KEY = "chave-de-teste-CANARIO-0123456789"  # a canary, not a real key


def executable(folder, name=NAME):
    folder.mkdir(parents=True)
    file = folder / name
    file.write_text("", encoding="utf-8")
    os.chmod(file, 0o755)
    return file


# ---------- finding it ----------

def test_the_claude_on_path_is_the_one_found(tmp_path):
    on_path = executable(tmp_path / "bin")
    executable(tmp_path / "home" / ".local" / "bin")  # PATH comes first

    assert connection.find(path=str(tmp_path / "bin"), home=tmp_path / "home") == str(on_path)


def test_off_path_it_is_found_where_the_native_installer_puts_it(tmp_path):
    installed = executable(tmp_path / "home" / ".local" / "bin")
    (tmp_path / "empty").mkdir()

    assert connection.find(path=str(tmp_path / "empty"), home=tmp_path / "home") == str(installed)


def test_nothing_is_found_on_a_machine_without_claude_code(tmp_path, monkeypatch):
    monkeypatch.setattr(connection, "SYSTEM", [])  # this machine's own /usr/local/bin and the like
    (tmp_path / "empty").mkdir()
    (tmp_path / "home").mkdir()
    if sys.platform == "win32":  # npm's shim alone does not count: the Agent SDK refuses to run a .cmd
        executable(tmp_path / "npm", "claude.cmd")

    assert connection.find(path=os.pathsep.join([str(tmp_path / "empty"), str(tmp_path / "npm")]),
                           home=tmp_path / "home") is None


# ---------- what it says about itself ----------

def test_a_signed_in_claude_code_gives_its_version_and_its_kind_of_login_and_nothing_personal(tmp_path):
    exe = make_fake_claude(tmp_path)

    found = connection.inspect(exe)

    assert found == {"found": True, "path": str(exe), "responds": True, "version": "2.1.211", "login": True,
                     "method": "claude.ai", "plan": "max"}
    assert "example.com" not in json.dumps(found) and "org-de-teste" not in json.dumps(found)


def test_a_version_that_cannot_be_read_is_none_and_the_rest_is_still_asked(tmp_path):
    exe = make_fake_claude(tmp_path, version="claude: versão de desenvolvimento")

    found = connection.inspect(exe)

    assert (found["responds"], found["version"], found["login"]) == (True, None, True)


def test_a_claude_code_without_a_login_says_so(tmp_path):
    found = connection.inspect(make_fake_claude(tmp_path, status=LOGGED_OUT))

    assert (found["responds"], found["login"], found["method"], found["plan"]) == (True, False, "none", None)


def test_a_claude_code_too_old_to_tell_its_login_leaves_it_unknown(tmp_path):
    found = connection.inspect(make_fake_claude(tmp_path, status=None))

    assert (found["responds"], found["version"], found["login"]) == (True, "2.1.211", None)


def test_an_executable_that_fails_does_not_respond_and_a_missing_one_is_not_found(tmp_path):
    broken = connection.inspect(make_fake_claude(tmp_path, version_exit=1))
    missing = connection.inspect(tmp_path / "nowhere" / NAME)

    assert (broken["found"], broken["responds"], broken["version"], broken["login"]) == (True, False, None, None)
    assert (missing["found"], missing["responds"]) == (False, False)
    assert connection.inspect(None)["found"] is False


def test_the_questions_never_carry_an_api_key_or_a_claude_variable(tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", KEY)
    monkeypatch.setenv("CLAUDE_CODE_OAUTH_TOKEN", KEY)

    connection.inspect(make_fake_claude(tmp_path))

    assert variables_seen(tmp_path) == ""


# ---------- the installed Claude Code's login, or the person's API key ----------

def studio(home, api_key=None, choice=None):
    if choice:
        (home / "connection.json").write_text(json.dumps({"auth": choice}), encoding="utf-8")
    return SimpleNamespace(home=home, api_key=api_key)


def test_a_key_in_the_environment_alone_never_moves_a_chat_to_the_api_key(tmp_path):
    state = studio(tmp_path, api_key=KEY)

    assert connection.auth(state) == "claude"
    assert connection.child_env(state) == {}


def test_the_key_goes_to_the_chat_only_after_the_person_chose_it(tmp_path):
    state = studio(tmp_path, api_key=KEY, choice="api-key")

    assert connection.auth(state) == "api-key"
    assert connection.child_env(state)["ANTHROPIC_API_KEY"] == KEY


def test_with_the_key_the_shell_commands_of_the_agent_never_see_it(tmp_path):
    # the CLI keeps the key for its API calls and strips it from Bash, PowerShell and hooks (code.claude.com, env-vars)
    state = studio(tmp_path, api_key=KEY, choice="api-key")

    assert connection.child_env(state)["CLAUDE_CODE_SUBPROCESS_ENV_SCRUB"] == "1"


def test_a_choice_of_the_key_without_a_key_falls_back_to_the_login(tmp_path):
    state = studio(tmp_path, choice="api-key")

    assert connection.auth(state) == "claude"
    assert connection.child_env(state) == {}


def test_the_choice_of_the_login_wins_over_a_key_that_is_there(tmp_path):
    state = studio(tmp_path, api_key=KEY, choice="claude")

    assert connection.auth(state) == "claude"
    assert connection.child_env(state) == {}


# ---------- an executable the Agent SDK refuses ----------

@pytest.mark.skipif(sys.platform != "win32", reason="the SDK refuses .cmd and .bat only on Windows")
def test_npm_s_claude_cmd_given_in_the_argument_counts_as_missing_and_the_screen_says_why(tmp_path):
    shim = executable(tmp_path / "npm", "claude.cmd")
    state = SimpleNamespace(home=tmp_path, api_key=None, probe=True, claude_arg=str(shim), claude=str(shim),
                            fake_agent=None, extras={})

    assert connection.missing(state) is True
    with ThreadPoolExecutor(1) as pool:  # a thread of its own: Playwright's tests keep a loop running in this one
        shown = pool.submit(asyncio.run, connection.status(state)).result()
    assert (shown["found"], shown["batch"], shown["ok"]) == (True, True, False)
