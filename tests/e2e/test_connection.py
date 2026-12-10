"""The Conexão screen (docs/DISTRIBUICAO.md): the studio runs with the Claude Code the person installed, says what it
found, and never takes part in a login. Each studio here gets a stand-in executable through --claude, on a project of
the template, so these tests need neither the author's kit nor a real Claude Code."""
import json
import sys
import tempfile
from pathlib import Path

import pytest
from playwright.sync_api import expect

from deck_studio.features.connection import INSTALL_URL
from deck_studio.templates import fill_template
from tests.e2e.conftest import built, open_studio, run_studio, wait_until
from tests.helpers.fake_claude import LOGGED_IN, LOGGED_OUT, make_fake_claude, set_fake_claude, variables_seen
from tests.helpers.kit_copy import PREFIX, remove_kit_copy

KEY = "chave-de-teste-CANARIO-0123456789abcdef"  # a canary, not a real key


@pytest.fixture(scope="module")
def project():
    """A project of the template, as Deck Studio makes them."""
    kit = Path(tempfile.mkdtemp(prefix=PREFIX))  # remove_kit_copy deletes it
    try:
        fill_template(kit, {"TITLE": "Conexão", "LANG": "pt-BR", "LANGUAGE": "Português (Brasil)",
                            "PDF": "context/relatorio.pdf", "SLUG": "conexao"})
        (kit / "studio.json").write_text(json.dumps({"title": "Conexão", "format": "html", "language": "pt"}),
                                         encoding="utf-8")
        yield kit
    finally:
        remove_kit_copy(kit)


def screen(page):
    return page.get_by_role("dialog", name="Conexão")


def send(page, text):
    box = page.get_by_role("textbox", name="Mensagem")
    box.fill(text)
    box.press("Enter")


def answers(page):
    return page.get_by_role("log", name="Conversa").get_by_role("article", name="Claude")


def test_the_first_opening_says_what_it_found_and_later_openings_do_not_ask_again(project, tmp_path, page):
    claude = make_fake_claude(tmp_path)
    with run_studio("--claude", claude, kit=project) as s:
        open_studio(page, s)
        expect(screen(page)).to_be_visible()
        expect(screen(page)).to_contain_text(f"Encontrado em {claude}")
        expect(screen(page)).to_contain_text("Responde")
        expect(screen(page)).to_contain_text("2.1.211")
        expect(screen(page)).to_contain_text("Com login: assinatura (max)")
        expect(screen(page)).not_to_contain_text("example.com")  # the status' e-mail stays with Claude Code
        # no key in the environment: nothing to choose
        expect(screen(page).get_by_role("radio", name="O login do seu Claude Code")).to_be_checked()
        expect(screen(page).get_by_role("radio", name="A sua chave de API")).to_be_disabled()
        screen(page).get_by_role("button", name="Fechar").click()

        open_studio(page, s)
        expect(page.get_by_role("button", name="Conexão")).to_have_attribute("data-state", "ok")
        expect(screen(page)).to_have_count(0)
        page.get_by_role("button", name="Conexão").click()  # the screen stays one click away
        expect(screen(page)).to_contain_text("2.1.211")


def test_without_claude_code_the_screen_links_the_official_install_page_and_no_chat_starts(project, tmp_path, page, api):
    with run_studio("--claude", tmp_path / "nowhere" / "claude", kit=project) as s:
        open_studio(page, s)
        expect(screen(page)).to_contain_text("Não encontrado neste computador")
        expect(screen(page).get_by_role("link")).to_have_attribute("href", INSTALL_URL)
        screen(page).get_by_role("button", name="Fechar").click()

        send(page, "#scenario:hello")
        expect(screen(page)).to_contain_text("Não encontrado neste computador")  # the screen comes back at once
        screen(page).get_by_role("button", name="Fechar").click()
        expect(page.get_by_role("alert")).to_contain_text("O Deck Studio não achou um Claude Code que ele possa rodar")
        expect(answers(page)).to_have_count(0)

        open_studio(page, s)  # still missing: the screen comes back by itself
        expect(screen(page)).to_contain_text("Não encontrado neste computador")


def test_without_a_login_the_screen_names_the_terminal_command_and_offers_no_login_of_its_own(project, tmp_path, page):
    claude = make_fake_claude(tmp_path, status=LOGGED_OUT)
    with run_studio("--claude", claude, kit=project) as s:
        open_studio(page, s)
        expect(screen(page)).to_contain_text("Sem login")
        expect(screen(page).get_by_role("status")).to_contain_text("claude auth login")
        expect(page.get_by_role("button", name="Conexão")).to_have_attribute("data-state", "attention")
        # nothing to type a password, a token or a key into, and no page of Anthropic's inside the app
        expect(screen(page).locator("input:not([type=radio]), textarea, iframe")).to_have_count(0)

        set_fake_claude(tmp_path, status=LOGGED_IN)  # the person signed in, in their own terminal
        screen(page).get_by_role("button", name="Conferir de novo").click()
        expect(screen(page)).to_contain_text("Com login: assinatura (max)")
        expect(screen(page).get_by_role("status")).to_have_count(0)


def test_a_version_that_cannot_be_read_is_said_so(project, tmp_path, page):
    claude = make_fake_claude(tmp_path, version="sem número")
    with run_studio("--claude", claude, kit=project) as s:
        open_studio(page, s)
        expect(screen(page)).to_contain_text("Não deu para ler a versão")
        expect(screen(page)).to_contain_text("Com login: assinatura (max)")


def test_the_api_key_of_the_environment_is_used_only_after_the_author_chooses_it(project, tmp_path, page):
    claude = make_fake_claude(tmp_path)
    with run_studio("--claude", claude, kit=project, env={"ANTHROPIC_API_KEY": KEY}) as s:
        open_studio(page, s)
        expect(screen(page)).to_contain_text("ANTHROPIC_API_KEY definida no ambiente")
        expect(screen(page).get_by_role("radio", name="O login do seu Claude Code")).to_be_checked()
        screen(page).get_by_role("button", name="Fechar").click()

        send(page, "#scenario:connection")  # the login, though the key is in the environment
        expect(answers(page).last).to_have_text(f"Credencial: claude. Executável: {claude.name}.")
        send(page, "#scenario:own-key")  # a session that would bill a key the author did not choose
        expect(page.get_by_role("alert")).to_contain_text("Chat recusado")

        page.get_by_role("button", name="Conexão").click()
        screen(page).get_by_role("radio", name="A sua chave de API").check()
        expect(screen(page).get_by_role("radio", name="A sua chave de API")).to_be_checked()
        screen(page).get_by_role("button", name="Fechar").click()
        send(page, "#scenario:own-key")
        expect(answers(page).last).to_have_text(f"Credencial: api-key. Executável: {claude.name}.")

        assert KEY not in page.content()  # the page knows there is a key, never which


def test_a_claude_code_signed_in_with_a_console_key_answers_though_its_session_bills_a_key(project, tmp_path, page):
    # what `claude auth status` 2.1.340 says for a Console login: the key is the person's own, not one by surprise
    claude = make_fake_claude(tmp_path, status={"loggedIn": True, "authMethod": "api_key", "apiProvider": "firstParty",
                                                "apiKeySource": "/login managed key"})
    with run_studio("--claude", claude, kit=project) as s:
        open_studio(page, s)
        expect(screen(page)).to_contain_text("Com login: conta do Console, cobrada pela API")
        screen(page).get_by_role("button", name="Fechar").click()

        send(page, "#scenario:own-key")
        expect(answers(page).last).to_have_text(f"Credencial: claude. Executável: {claude.name}.")


def test_a_choice_made_in_another_window_applies_to_an_open_chat_from_its_next_message(project, tmp_path, api):
    claude = make_fake_claude(tmp_path)
    with run_studio("--claude", claude, kit=project, env={"ANTHROPIC_API_KEY": KEY}) as s:
        def answer(text):
            r = api.post(f"{s.base}/api/chats/{chat}/messages", headers=s.headers, data={"text": "#scenario:connection"})
            assert r.status == 202, r.text()
            wait_until(lambda: any(m.get("text") == text for m in
                                   api.get(f"{s.base}/api/chats", headers=s.headers).json()[0]["messages"]), message=text)
            wait_until(lambda: not api.get(f"{s.base}/api/status", headers=s.headers).json()["busy"], message="idle")

        assert api.post(f"{s.base}/api/connection", headers=s.headers, data={"auth": "api-key"}).ok
        chat = api.post(f"{s.base}/api/chats", headers=s.headers, data={}).json()["id"]
        answer(f"Credencial: api-key. Executável: {claude.name}.")
        # a project's studio shares connection.json: the person went back to the login there
        (s.data / "connection.json").write_text(json.dumps({"auth": "claude", "seen": True}), encoding="utf-8")
        answer(f"Credencial: claude. Executável: {claude.name}.")


def test_the_api_key_never_reaches_a_log_a_file_or_an_answer_of_the_server(project, tmp_path, api):
    claude = make_fake_claude(tmp_path / "claude")
    config = tmp_path / "config.json"  # the studio build stands in for every other child: it fails if it sees the key
    config.write_text(json.dumps({"studioBuild": [sys.executable, "-c", (
        "import os, sys; sys.exit(any(k.upper().startswith(('ANTHROPIC_', 'CLAUDE')) for k in os.environ))")]}),
        encoding="utf-8")
    with run_studio("--claude", claude, "--config", config, kit=project, env={"ANTHROPIC_API_KEY": KEY},
                    capture=True) as s:
        said = []

        def call(path, body=None):
            r = (api.post if body is not None else api.get)(f"{s.base}{path}", headers=s.headers,
                                                             **({"data": body} if body is not None else {}))
            said.append(r.text())
            return r.json()

        assert built(s, api)["ok"] is True
        assert call("/api/connection")["apiKey"] is True
        assert call("/api/connection", {"auth": "api-key", "seen": True})["auth"] == "api-key"
        chat = call("/api/chats", {})["id"]
        call(f"/api/chats/{chat}/messages", {"text": "#scenario:own-key"})
        wait_until(lambda: any(m.get("text") == f"Credencial: api-key. Executável: {claude.name}."
                               for m in call("/api/chats")[0]["messages"]), message="the answer on the API key")
        for path in ["/api/status", "/api/settings", "/api/connection"]:
            call(path)

        assert KEY not in "".join(said)
        assert json.loads((s.data / "connection.json").read_text(encoding="utf-8")) == {"auth": "api-key", "seen": True}
        written = [f for root in (s.data, s.kit) for f in root.rglob("*") if f.is_file()]
        assert len(written) > 10  # the chat, the settings of the connection, the project
        assert [f for f in written if KEY.encode() in f.read_bytes()] == []
        assert variables_seen(tmp_path / "claude") == ""  # nor the executable's two questions
    assert KEY not in "".join(s.output)  # all the server printed, stderr included
    assert any("DECK_STUDIO_URL=" in line for line in s.output)
