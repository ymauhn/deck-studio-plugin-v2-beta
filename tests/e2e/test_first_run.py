"""A studio started with no kit (no --kit, no STUDIO_KIT), as on a computer that just installed it: it makes a first
project from the template, lists it like any other and opens on it; the next start opens the same project. A link
that ends in #projetos opens on the Projetos panel (the first run's browser tab gets it).

No deck kit is needed here: these run on every computer and in the CI. The profile (the projects folder) and the
home are temp folders."""
import os
import subprocess
import sys
from contextlib import contextmanager

from playwright.sync_api import expect

from deck_studio import projects
from deck_studio.core import plataforma
from tests.e2e.conftest import ROOT, SCENARIOS, _read_url, wait_until


def start_no_kit(profile):
    """`python -m deck_studio` with no kit, the user's folder being `profile`."""
    profile = profile.resolve()  # the long form of a Windows short name (the CI's %TEMP%), as the studio names paths
    env = {k: v for k, v in os.environ.items() if k != "STUDIO_KIT"}
    env.update(USERPROFILE=str(profile), HOME=str(profile))
    return subprocess.Popen(
        [sys.executable, "-m", "deck_studio", "--home", str(profile / "home"), "--port", "0", "--no-open",
         "--fake-agent", str(SCENARIOS)],
        cwd=ROOT, stdout=subprocess.PIPE, text=True, encoding="utf-8", env=env, **plataforma.NEW_GROUP)


@contextmanager
def no_kit_studio(profile, lines=None):
    """A studio started with no kit; yields its launch URL, and its output goes into `lines`."""
    proc = start_no_kit(profile)
    try:
        yield _read_url(proc, 60, lines)
    finally:
        plataforma.kill_tree(proc.pid)
        proc.wait()


def test_with_no_kit_the_studio_makes_a_first_project_and_the_next_start_opens_it_again(tmp_path):
    folder = tmp_path.resolve() / "Deck Studio" / "Primeira apresentação"
    for first in (True, False):
        lines = []
        with no_kit_studio(tmp_path, lines) as url:
            # only the first start says it made the project; the same flag gives its browser tab the #projetos link
            assert (f"Primeira abertura: criei o projeto em {folder}." in lines) is first, lines
            listed = projects.call(url, "/api/projects")
            assert listed["current"] == {"name": "Primeira apresentação", "path": str(folder)}
            (project,) = listed["projects"]  # no default kit in the list, and no second first project
            assert {k: project.get(k) for k in ("name", "slug", "path", "format", "language", "here", "url")} == {
                "name": "Primeira apresentação", "slug": "primeira-apresentacao", "path": str(folder), "format": "html",
                "language": "pt", "here": True, "url": url}
            # it runs on the project's own data dir, as when Projetos opens it, and listing the projects left its
            # lock on that data dir in place (on POSIX, a studio that read its own studio.lock dropped the lock)
            assert projects.running_url(tmp_path.resolve() / "home" / "projects" / "primeira-apresentacao") == url
            build = wait_until(lambda: (b := projects.call(url, "/api/status")["build"])["ok"] is not None and b,
                               timeout=60, message="the first build")
            assert build["ok"], build
    assert [p.name for p in folder.parent.iterdir()] == ["Primeira apresentação"]


def test_two_studios_started_at_once_with_no_kit_make_one_first_project(tmp_path):
    procs = [start_no_kit(tmp_path) for _ in range(2)]  # as two double clicks on Abrir Deck Studio.cmd
    try:
        urls = []
        for proc in procs:  # the second one opens the first one's project: it shows its URL, or ends while it starts
            try:
                urls.append(_read_url(proc, 60))
            except RuntimeError:
                pass
        assert urls
        home = tmp_path.resolve() / "home"
        assert [p["slug"] for p in projects.registry(home)] == ["primeira-apresentacao"]
        assert [p.name for p in (home / "projects").iterdir()] == ["primeira-apresentacao"]
        assert [p.name for p in (tmp_path / "Deck Studio").iterdir()] == ["Primeira apresentação"]
    finally:
        for proc in procs:
            plataforma.kill_tree(proc.pid)
            proc.wait()


def test_a_link_that_ends_in_projetos_opens_on_the_projetos_panel(tmp_path, page):
    with no_kit_studio(tmp_path) as url:
        page.goto(url)
        panel = page.get_by_role("dialog", name="Projetos")
        expect(page.get_by_role("button", name="Projetos")).to_be_visible()
        expect(panel).to_be_hidden()
        page.goto(f"{url}#projetos")
        page.reload()  # a change of hash alone does not load the page again
        expect(panel).to_be_visible()
        expect(panel.get_by_role("list", name="Projetos").get_by_role("listitem").first).to_contain_text(
            "Primeira apresentação")
