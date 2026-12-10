"""Conexão: the chats run on the Claude Code the person installed and signed in to, as Anthropic publishes it.

Deck Studio looks for that executable (`find`), asks it two read-only questions (`inspect`: `claude --version` and
`claude auth status`, neither starts a session nor calls a model) and gives its path to the Agent SDK as `cli_path`,
so the copy the SDK wheel bundles is never the one that runs. Signing in happens in the person's own terminal, in
Claude Code's own flow: this app has no login screen, never reads the credentials file, and never asks for, stores
or forwards a password or a token.

One credential does pass through this process: an API key the person put in ANTHROPIC_API_KEY themselves. `__main__`
takes it out of the environment at startup and keeps it in memory (`state.api_key`); it reaches the SDK's child only
after the person chose "api-key" on the Conexão screen. It is never written to a file, logged or sent to the page,
which only learns whether one is set.

GET /api/connection is what the screen shows; POST takes {auth?: "claude" | "api-key", seen?: true}. The choice and
`seen` are kept in <home>/connection.json, which every project's studio shares. docs/DISTRIBUICAO.md has the rules
this follows."""
import asyncio
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

from fastapi import APIRouter, Request

from deck_studio.core import plataforma
from deck_studio.server.api import ApiError, json_body

INSTALL_URL = "https://code.claude.com/docs/en/setup"  # Anthropic's own install page
AUTHS = ("claude", "api-key")
# `claude auth status` methods that bill a key or a cloud provider of the person's own, not a subscription
KEYED = {"api_key", "api_key_helper", "third_party"}
TIMEOUT = 15  # seconds for one question to the CLI
# where Claude Code's installers put it besides PATH. Windows: only the native claude.exe, since the Agent SDK
# refuses npm's claude.cmd shim there
SYSTEM = [] if plataforma.WINDOWS else [Path("/usr/local/bin/claude"), Path("/opt/homebrew/bin/claude")]
HOME = [".local/bin/claude.exe"] if plataforma.WINDOWS else [
    ".local/bin/claude", ".npm-global/bin/claude", "node_modules/.bin/claude", ".yarn/bin/claude",
    ".claude/local/claude"]

router = APIRouter()


def find(path=None, home=None):
    """The person's own Claude Code executable, or None: PATH first (`path`, by default the process's), then the
    usual places under `home` and on the system."""
    if hit := shutil.which("claude.exe" if plataforma.WINDOWS else "claude", path=path):
        return hit
    home = Path(home or Path.home())
    return next((str(p) for p in [*(home / rel for rel in HOME), *SYSTEM] if p.is_file()), None)


def _ask(exe, *args):
    """(exit code, stdout) of one quick call of the CLI, or None when it does not run. It gets no ANTHROPIC_* or
    CLAUDE* variable, so it answers about the sign-in the person's Claude Code keeps itself."""
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("ANTHROPIC_", "CLAUDE"))}
    try:
        done = subprocess.run([str(exe), *args], capture_output=True, text=True, encoding="utf-8", errors="replace",
                              stdin=subprocess.DEVNULL, timeout=TIMEOUT, env=env, creationflags=plataforma.NO_WINDOW)
    except (OSError, subprocess.SubprocessError):
        return None
    return done.returncode, done.stdout


def inspect(exe):
    """What the executable says about itself: {found, path, responds, version, login, method, plan}. `login` is
    None when it cannot say (a Claude Code older than `claude auth status`). Of the status, only whether there is a
    sign-in, its kind and its plan are read: never the e-mail, the organization or any credential."""
    out = {"found": bool(exe) and Path(exe).is_file(), "path": str(exe) if exe else None, "responds": False,
           "version": None, "login": None, "method": None, "plan": None}
    if not out["found"]:
        return out
    version = _ask(exe, "--version")
    out["responds"] = bool(version) and version[0] == 0
    if not out["responds"]:
        return out
    number = re.match(r"\s*(\d+\.\d+\.\d+[\w.+-]*)", version[1])  # "2.1.211 (Claude Code)"
    out["version"] = number[1] if number else None
    status = _ask(exe, "auth", "status")  # JSON; exit code 1 when there is no sign-in
    try:
        info = json.loads(status[1]) if status else None
    except ValueError:
        info = None
    if isinstance(info, dict) and isinstance(info.get("loggedIn"), bool):
        word = lambda v: v[:40] if isinstance(v, str) and v else None  # noqa: E731
        out.update(login=info["loggedIn"], method=word(info.get("authMethod")), plan=word(info.get("subscriptionType")))
    return out


def saved(state):
    """<home>/connection.json: {auth?, seen?}."""
    try:
        data = json.loads((state.home / "connection.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def auth(state):
    """What a chat runs on: "api-key" only when the person chose it and the key is there, otherwise "claude", the
    sign-in of their own Claude Code. A key in the environment alone never switches a chat to API billing."""
    return "api-key" if saved(state).get("auth") == "api-key" and state.api_key else "claude"


def child_env(state):
    """The variables a chat's Claude Code child gets for the credential: the key, when it is the choice. With it goes
    CLAUDE_CODE_SUBPROCESS_ENV_SCRUB, so the CLI keeps the key for its own API calls and strips it from every process
    it starts (Bash, PowerShell, hooks, stdio MCP servers): an `echo $ANTHROPIC_API_KEY` the agent runs, by mistake or
    by an instruction planted in a PDF, prints nothing. With the scrub the CLI ignores a permissions.defaultMode from
    settings (its own message, 2.1.340); these sessions set permission_mode "default" and decide every call in their
    PreToolUse hook anyway."""
    if auth(state) != "api-key":
        return {}
    return {"ANTHROPIC_API_KEY": state.api_key, "CLAUDE_CODE_SUBPROCESS_ENV_SCRUB": "1"}


def batch(state):
    """Whether the executable is a .cmd or .bat script on Windows, like npm's claude.cmd shim given in --claude: the
    Agent SDK refuses to run one there. The scripted agent runs no CLI, so a test's stand-in may be one."""
    return plataforma.WINDOWS and not state.fake_agent and Path(state.claude or "").suffix.lower() in (".cmd", ".bat")


def missing(state):
    """Whether no chat can start: there is no Claude Code executable the SDK will run. Without --claude it is looked
    for again while there is none, so one installed since the studio opened is found."""
    if not state.probe:
        return False
    if not state.claude_arg and not (state.claude and Path(state.claude).is_file()):
        state.claude = find()
    return not (state.claude and Path(state.claude).is_file()) or batch(state)


async def status(state, refresh=False):
    """What the Conexão screen shows. The executable is asked once and again on `refresh` (the screen, each time it
    opens): a Claude Code installed or signed in meanwhile is found then. A studio on the scripted agent with no
    --claude has nothing to ask (`test`)."""
    if refresh or "connection" not in state.extras:
        missing(state)
        state.extras["connection"] = (await asyncio.to_thread(inspect, state.claude) if state.probe
                                      else {**inspect(None), "test": True})
    probe, chosen, test = state.extras["connection"], auth(state), not state.probe
    shim = batch(state)
    ok = test or (not shim and probe["responds"] and (chosen == "api-key" or probe["login"] is not False))
    return {**probe, "batch": shim, "apiKey": bool(state.api_key), "auth": chosen, "ok": ok,
            "seen": test or bool(saved(state).get("seen")), "installUrl": INSTALL_URL}


@router.get("/api/connection")
async def get_connection(request: Request):
    return await status(request.app.state.studio, refresh=True)


@router.post("/api/connection")
async def set_connection(request: Request):
    state = request.app.state.studio
    body = await json_body(request)
    data = saved(state)
    if "auth" in body:
        if body["auth"] not in AUTHS:
            raise ApiError(400, "auth", "Conexão desconhecida.")
        if body["auth"] == "api-key" and not state.api_key:
            raise ApiError(409, "no-key", "Não há chave de API no ambiente. Feche o Deck Studio, defina "
                                          "ANTHROPIC_API_KEY no terminal e abra de novo.")
        data["auth"] = body["auth"]  # each chat, here or in another window, reconnects on its next message
    if body.get("seen") is True:
        data["seen"] = True
    state.home.mkdir(parents=True, exist_ok=True)
    (state.home / "connection.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    return await status(state)
