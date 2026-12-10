"""A stand-in for the Claude Code executable, for the two questions Conexão asks it (`--version`, `auth status`).

It answers from fake-claude.json beside it, which a test may rewrite, and writes the name of every ANTHROPIC_* or
CLAUDE* variable it was started with to fake-claude-env.txt: Conexão must give it none."""
import json
import os
import sys
from pathlib import Path

LOGGED_IN = {"loggedIn": True, "authMethod": "claude.ai", "apiProvider": "firstParty", "subscriptionType": "max",
             "email": "pessoa@example.com", "orgId": "org-de-teste", "orgName": "Organização de Teste"}
LOGGED_OUT = {"loggedIn": False, "authMethod": "none", "apiProvider": "firstParty"}

SCRIPT = '''import json, os, sys
from pathlib import Path
here = Path(__file__).parent
spec = json.loads((here / "fake-claude.json").read_text(encoding="utf-8"))
seen = sorted(k for k in os.environ if k.upper().startswith(("ANTHROPIC_", "CLAUDE")))
if seen:
    with open(here / "fake-claude-env.txt", "a", encoding="utf-8") as f:
        f.write(" ".join(seen) + "\\n")
args = sys.argv[1:]
if args == ["--version"]:
    print(spec["version"])
    sys.exit(spec["versionExit"])
if args == ["auth", "status"] and spec["status"] is not None:
    print(json.dumps(spec["status"]))
    sys.exit(0 if spec["status"].get("loggedIn") else 1)
print("error: unknown command", file=sys.stderr)
sys.exit(2)
'''


def set_fake_claude(folder, version="2.1.211 (Claude Code)", status=LOGGED_IN, version_exit=0):
    """What the stand-in in `folder` answers from now on; status None plays a Claude Code without `auth status`."""
    (Path(folder) / "fake-claude.json").write_text(
        json.dumps({"version": version, "versionExit": version_exit, "status": status}), encoding="utf-8")


def make_fake_claude(folder, **answers):
    """Write the stand-in into `folder` and return its path: claude.cmd on Windows, an executable `claude` elsewhere."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "fake_claude.py").write_text(SCRIPT, encoding="utf-8")
    set_fake_claude(folder, **answers)
    if sys.platform == "win32":
        exe = folder / "claude.cmd"
        exe.write_text(f'@"{sys.executable}" "{folder / "fake_claude.py"}" %*\r\n', encoding="utf-8", newline="")
    else:
        exe = folder / "claude"
        exe.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{folder / "fake_claude.py"}" "$@"\n', encoding="utf-8")
        os.chmod(exe, 0o755)
    return exe


def variables_seen(folder):
    """The ANTHROPIC_* and CLAUDE* variable names the stand-in was ever started with ("" when none)."""
    record = Path(folder) / "fake-claude-env.txt"
    return record.read_text(encoding="utf-8") if record.is_file() else ""
