"""The artifact port (artefato/index.html): one page, served here by a plain local server, driven in a real browser.

Outside claude.ai the page has no window.claude, so these tests cover the manual editor, the exports and the page
without its chat. The chat's tools and the downloads capability run against a stand-in that follows the documented
contract of claude.use("sample") and claude.use("downloads"); only a published artifact shows the real ones.
"""
import base64
import json
import re
import subprocess
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from playwright.sync_api import expect

from deck_studio.templates import fill_template

ROOT = Path(__file__).resolve().parents[2]
SLIDES = "#deck-view section.slide"

# a stand-in for the artifact runtime: `sample` runs window.__script (the test's own), `downloads` keeps what it is given
FAKE_CLAUDE = """
window.__saved = [];
window.claude = { use: async (name) => {
  if (name === 'downloads') return { save: async (f) => { window.__saved.push({ filename: f.filename, data: String(f.data) }); return { status: 'saved' }; } };
  if (name !== 'sample') return null;
  const sample = async (input, opts) => { window.__asked = input; window.__cache = opts.cache; return window.__script(input, opts); };
  sample.limits = async () => ({ maxPromptBytes: 262144, tools: { maxCount: 16 } });
  return sample;
} };
"""


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@pytest.fixture(scope="module")
def artefato():
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=str(ROOT / "artefato")))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}/index.html"
    server.shutdown()


@pytest.fixture
def errors(page):
    """Console errors and uncaught exceptions of the page. The fonts answer empty: the tests stay off the network."""
    found = []
    page.on("console", lambda m: found.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: found.append(str(e)))
    page.route(re.compile(r"^https://fonts\.(googleapis|gstatic)\.com/"),
               lambda route: route.fulfill(status=200, content_type="text/css", body=""))
    return found


def title_of(page, n):
    return page.locator(SLIDES).nth(n - 1).locator("h2.title")


def retype(page, locator, text):
    locator.dblclick()
    page.keyboard.press("Control+A")
    page.keyboard.type(text)
    page.keyboard.press("Enter")


def download(page, kind):
    """The text of an export, through the browser's own download (the page outside claude.ai)."""
    if page.locator("#export").is_hidden():
        page.click("#btn-export")
    with page.expect_download() as got:
        page.click(f'[data-save="{kind}"]')
    return Path(got.value.path()).read_text(encoding="utf-8"), got.value.suggested_filename


def test_index_is_what_the_script_makes():
    done = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "montar_artefato.py"), "--check"],
                          capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stdout + done.stderr


@pytest.mark.parametrize("width", [1280, 400])
def test_open_edit_undo_export(page, artefato, errors, width):
    page.set_viewport_size({"width": width, "height": 800})
    page.goto(artefato)
    # opens on the example deck, with the chat gone and one line saying why
    expect(page.locator(SLIDES)).to_have_count(5)
    expect(page.locator("#pos")).to_have_text("1 / 5")
    expect(page.locator("#chat")).to_be_hidden()
    expect(page.locator("#chat-off")).to_contain_text("O editor manual continua funcionando")
    expect(page.locator(".foot")).to_contain_text("não faz Beamer, build com Node, PDF")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "the page scrolls sideways"
    assert page.locator(SLIDES).nth(2).locator("svg rect.bar").count() == 5  # the kit's chart component, drawn

    # keyboard, then the buttons
    page.keyboard.press("ArrowRight")
    expect(page.locator("#pos")).to_have_text("2 / 5")
    expect(title_of(page, 2)).to_be_in_viewport()
    page.click("#btn-next")
    page.click("#btn-prev")
    expect(page.locator("#pos")).to_have_text("2 / 5")
    # a swipe is the scroller's own scrolling: the page follows it
    page.locator("#deck-view .ds-scroller").evaluate("(s) => s.scrollTo({ left: s.clientWidth * 3, behavior: 'instant' })")
    expect(page.locator("#pos")).to_have_text("4 / 5")
    page.keyboard.press("Home")
    page.keyboard.press("ArrowRight")
    expect(page.locator("#pos")).to_have_text("2 / 5")

    # a double click edits the text in place; the change has its undo
    retype(page, title_of(page, 2), "Um título <b>novo</b> & direto")
    expect(title_of(page, 2)).to_have_text("Um título <b>novo</b> & direto")
    assert title_of(page, 2).locator("b").count() == 0  # typed markup is text
    expect(page.locator("#status")).to_contain_text("Texto alterado no slide 2")
    page.locator("#status button", has_text="Desfazer").click()
    expect(title_of(page, 2)).to_have_text("Um slide defende uma ideia só")
    expect(page.locator("#status")).to_contain_text("Desfeito")
    retype(page, title_of(page, 2), "Título final")

    # one text of a mixed box, then the box on the grid
    item = page.locator(SLIDES).nth(1).locator("ul.b > li").first
    retype(page, item.locator("b"), "defende")
    expect(item).to_have_text("O título defende a conclusão do slide")
    page.locator(SLIDES).nth(1).locator("p.accent").click()
    expect(page.locator("#box-what")).to_contain_text("colunas 6 a 12 de 12")
    page.click("#box-narrow")
    expect(page.locator("#box-what")).to_contain_text("colunas 6 a 11 de 12")
    page.click("#box-wide")
    page.click("#box-left")
    expect(page.locator("#box-what")).to_contain_text("colunas 5 a 11 de 12")

    kit, kit_name = download(page, "kit")
    assert kit_name == "deck-de-exemplo-slides.html"
    assert kit.count('<section class="slide') == 5
    assert '<h2 class="title">Título final</h2>' in kit and "O título <b>defende</b> a conclusão" in kit
    assert re.search(r'<p class="accent f" data-f="3" style="grid-column: ?5 / 12;?">', kit), kit
    assert "ds-t" not in kit and "ds-sel" not in kit and "contenteditable" not in kit  # the editor leaves no trace
    deck, deck_name = download(page, "deck")
    assert deck_name == "deck-de-exemplo.html"
    assert deck.startswith("<!doctype html>") and "<title>Deck de exemplo</title>" in deck
    assert "startDeck(COMPONENTS, {});" in deck and not re.search(r"\{\{[A-Z_]+\}\}|__(CSS|SLIDES|JS)__", deck)
    assert errors == []


def test_exports_present_build_and_reopen(page, artefato, errors, tmp_path):
    page.goto(artefato)
    retype(page, title_of(page, 1), "Meu deck")
    kit, _ = download(page, "kit")
    deck, _ = download(page, "deck")

    # the kit file builds in a real Deck Studio project, by the project's own deck/build.py
    project = tmp_path / "projeto"
    fill_template(project, {"TITLE": "Projeto", "LANG": "pt-BR", "LANGUAGE": "Português (Brasil)",
                            "PDF": "context/", "SLUG": "projeto"})
    for old in (project / "deck" / "src" / "slides").glob("*.html"):
        old.unlink()
    (project / "deck" / "src" / "slides" / "01-slides.html").write_text(kit, encoding="utf-8")
    built = subprocess.run([sys.executable, "-I", "-X", "utf8", str(project / "deck" / "build.py")],
                           capture_output=True, text=True, encoding="utf-8")
    assert built.returncode == 0, built.stdout + built.stderr
    dist = (project / "deck" / "dist" / "deck.html").read_text(encoding="utf-8")
    assert all(f'id="s0{n}"' in dist for n in range(1, 6)) and "Meu deck" in dist

    # the kit file and the built deck both reopen in the page
    for name, text in (("01-slides.html", kit), ("deck.html", deck)):
        page.click("#btn-example")
        expect(title_of(page, 1)).to_have_text("Deck de exemplo")
        page.set_input_files("#file", {"name": name, "mimeType": "text/html", "buffer": text.encode("utf-8")})
        expect(page.locator(SLIDES)).to_have_count(5)
        expect(title_of(page, 1)).to_have_text("Meu deck")
    assert errors == []

    # the built deck presents on its own: the kit's engine, its steps and its keys
    page.set_content(deck)
    assert page.evaluate("window.deck.state()") == {"slide": 1, "fragment": 0, "fragmentsOnSlide": 0, "total": 5,
                                                    "backups": 0, "label": "1"}
    page.keyboard.press("ArrowRight")
    page.keyboard.press("ArrowRight")
    assert page.evaluate("[window.deck.state().slide, window.deck.state().fragment]") == [2, 1]
    assert errors == []


# a 1x1 PNG, the image that comes along with the slides
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")
HOSTILE = """<!doctype html><html lang="en"><head><title>Hostile</title><script>window.__pwned = 1</script></head><body>
<section class="slide" id="a" onclick="window.__pwned = 1" data-loc="x:1:1" data-part="<img src=x onerror='window.__pwned = 1'>">
<h2 class="title" onmouseover="window.__pwned = 1">Kept title</h2>
<script>window.__pwned = 1</script>
<style>body { display: none }</style>
<img src="https://example.com/pixel.png" onerror="window.__pwned = 1" alt="remote">
<img src="x" onerror="window.__pwned = 1" alt="broken">
<img src="img/figura.png" alt="kit image"><img src="img/falta.png" alt="missing"><img src="img/../../x.png" alt="outside">
<a href="javascript:window.__pwned = 1">bad link</a> <a href="https://example.com/ok">good link</a>
<div style="color: red; background: url(https://example.com/bg.png); width: 10px">styled</div>
<iframe srcdoc="<script>parent.__pwned = 1</script>"></iframe>
<form action="https://example.com/"><input name="q" autofocus onfocus="window.__pwned = 1"><button>go</button></form>
<svg viewBox="0 0 10 10"><script>window.__pwned = 1</script><a xlink:href="javascript:window.__pwned = 1"><text>svg link</text></a><text>svg text</text>
<rect width="5" height="5" fill="url(https://example.com/paint.svg#p)" onload="window.__pwned = 1"></rect>
<rect width="5" height="5" fill="u\\72 l(https://example.com/esc-fill.svg#p)" stroke="u\\rl(https://example.com/esc-stroke.svg#p)"
 clip-path="\\75 rl(https://example.com/esc-clip.svg#p)" marker-end="u\\72 l(https://example.com/esc-marker.svg#p)"></rect>
<foreignObject><img src="x" onerror="window.__pwned = 1"></foreignObject><use href="https://example.com/s.svg#a"></use></svg>
<math><mtext><img src="x" onerror="window.__pwned = 1"></mtext></math>
<p><span data-component="NUMERO" data-opts='{"valor": 3, "sufixo": " <img src=x onerror=window.__pwned=1>"}'>3</span></p>
<div data-component="BARRAS" data-opts='{"itens": [{"rotulo": "a", "valor": 3, "cor": "url(https://example.com/cor.svg#p)"}]}'></div>
</section>
<section class="slide" id="a"><h2 class="title">Same id</h2></section>
<section class="slide"><h2 class="title">No id</h2></section>
</body></html>"""


def test_a_loaded_deck_is_cleaned(page, artefato, errors):
    asked = []
    page.on("request", lambda r: asked.append(r.url))
    page.goto(artefato)
    page.set_input_files("#file", [{"name": "hostile.html", "mimeType": "text/html", "buffer": HOSTILE.encode("utf-8")},
                                   {"name": "figura.png", "mimeType": "image/png", "buffer": PNG}])
    expect(page.locator(SLIDES)).to_have_count(3)
    expect(title_of(page, 1)).to_have_text("Kept title")
    expect(page.locator("#deck-title")).to_have_value("Hostile")
    expect(page.locator("#status")).to_contain_text("por isso de fora")
    expect(page.locator("#status")).to_contain_text("Imagens que não vieram junto: 1")
    page.locator(SLIDES).first.locator("a", has_text="good link").click()  # a link in a slide goes nowhere here
    title_of(page, 1).hover()
    kit, _ = download(page, "kit")
    deck, _ = download(page, "deck")
    assert page.evaluate("window.__pwned") is None
    assert not [u for u in asked if "example.com" in u]
    # data-* values stay as they came, as attribute text: the engine that reads them must treat them as text
    assert 'data-part="' in kit and 'data-component="NUMERO"' in kit
    inert = re.sub(r'data-(part|opts)="[^"]*"', "", kit)
    for gone in ("script", "__pwned", "javascript:", "onerror", "onclick", "url(", "iframe", "<form", "<input",
                 "foreignObject", "pixel.png", "data-loc", "<style", "<math", "svg link", "figura.png", "x.png"):
        assert gone not in inert, gone
    for kept in ("Kept title", 'href="https://example.com/ok"', 'src="data:image/png;base64,iVBOR', 'src="img/falta.png"',
                 "color: red", "width: 10px",
                 "svg text", "styled"):
        assert kept in kit, kept
    ids = re.findall(r'<section class="slide" id="([^"]*)"', kit)
    assert len(ids) == 3 and len(set(ids)) == 3 and all(ids)  # the kit's build asks for an id of its own per slide
    assert errors == []

    # the deck ready to present runs the kit's engine, which draws the part and the components: still only text
    page.set_content(deck)
    expect(page.locator("section.slide").first.locator(".hd > .part")).to_have_text("<img src=x onerror='window.__pwned = 1'>")
    expect(page.locator("section.slide").first.locator('[data-component="NUMERO"]')).to_contain_text("<img src=x")
    expect(page.locator("section.slide").first.locator('[data-component="BARRAS"] rect.bar')).to_have_attribute("fill", "var(--ink-2)")
    assert page.evaluate("window.__pwned") is None
    assert not [u for u in asked if "example.com" in u]  # nor the deck: a colour of data-opts never becomes a url()


# what "Claude" does in the chat test: it calls every page tool, then answers with text that looks like markup
SCRIPT = """
window.__script = async (input, opts) => {
  const call = async (name, args) => {
    try { return await opts.tools.find((t) => t.name === name).execute(args, { signal: new AbortController().signal }); }
    catch (e) { return `Error: ${e.message}`; }
  };
  window.__results = [
    await call('read_slide', { slide: 2 }),
    await call('set_text', { slide: 2, ref: 't1', text: 'Do Claude <img src=x onerror="window.__pwned = 1">' }),
    await call('move_box', { slide: 2, ref: 'b1', first: 1, last: 8 }),
    await call('add_slide', { after: 5, title: 'Conclusão', bullets: ['Um <b>ponto</b>', 'Outro ponto'], notes: 'Fale devagar.' }),
    await call('delete_slide', { slide: 1 }),
    await call('set_text', { slide: 99, ref: 't1', text: 'x' }),
    await call('set_text', { slide: 1, ref: 't99', text: 'x' }),
    await call('set_text', { slide: 1, ref: 't1', text: '   ' }),
    await call('move_box', { slide: 1, ref: 'b1', first: 9, last: 3 }),
  ];
  const text = 'Feito: <b>quatro</b> mudanças.';
  opts.onText({ text, delta: text });
  return { text, truncated: false, modelTierApplied: 'quick' };
};
"""


def test_chat_edits_the_deck_through_the_page_tools(page, artefato, errors):
    page.add_init_script(FAKE_CLAUDE + SCRIPT)
    page.set_viewport_size({"width": 1280, "height": 800})
    page.goto(artefato)
    expect(page.locator("#chat")).to_be_visible()
    expect(page.locator("#chat-off")).to_be_hidden()
    expect(page.locator("#chat-input")).to_be_enabled()
    page.keyboard.press("ArrowRight")
    page.locator(SLIDES).nth(1).locator("p.accent").click()
    page.fill("#chat-input", "Arrume este slide")
    page.click("#chat-send")
    expect(page.locator("#chat-log .msg.claude .body")).to_have_text("Feito: <b>quatro</b> mudanças.")
    assert page.locator("#chat-log b").count() == 0 and page.evaluate("window.__pwned") is None

    # what the page sent: one user turn, the rules at its head, then the current slide with the selected box marked
    asked = page.evaluate("window.__asked")
    assert [m["role"] for m in asked] == ["user"] and asked[0]["content"].startswith("You are the assistant inside Deck Studio")
    assert page.evaluate("window.__cache") is False  # a chat is never a replay
    sent = json.loads(asked[-1]["content"].split("\n\nThe author asks:")[0].split(":\n")[-1])
    assert asked[-1]["content"].endswith("The author asks:\nArrume este slide")
    assert [b for b in sent["boxes"] if b.get("selected")] == [{"ref": "b2", "is": "p.accent.col-b.f", "columns": "6-12",
                                                                "selected": True}]

    read, text, moved, added, deleted, *refused = page.evaluate("window.__results")
    assert read["slide"] == 2 and read["texts"][0] == {"ref": "t1", "in": "h2.title", "text": "Um slide defende uma ideia só"}
    assert read["boxes"][0] == {"ref": "b1", "is": "ul.b.col-a", "columns": "1-5"}
    assert text == {"text": 'Do Claude <img src=x onerror="window.__pwned = 1">'}
    assert moved == {"columns": "1-8"} and added == {"slide": 6, "slides": 6} and deleted == {"slides": 5}
    assert refused == ["Error: There is no slide 99: the deck has 5.", "Error: Slide 1 has no t99: it has t1 to t8.",
                       "Error: The text cannot be empty.", "Error: Columns go from 1 to 12, and first cannot be after last."]

    # the deck after the four changes (the old slide 1 is gone, so the old 2 is the first)
    expect(page.locator(SLIDES)).to_have_count(5)
    expect(title_of(page, 1)).to_have_text('Do Claude <img src=x onerror="window.__pwned = 1">')
    assert title_of(page, 1).locator("img").count() == 0
    expect(page.locator(SLIDES).first.locator("ul.b").first).to_have_class("b col-main")
    expect(title_of(page, 5)).to_have_text("Conclusão")
    expect(page.locator(SLIDES).nth(4).locator("li").first).to_have_text("Um <b>ponto</b>")

    # each change has its undo, in order: the last one first
    undo = page.locator("#chat-log .act button")
    expect(undo).to_have_count(4)
    assert [b.is_enabled() for b in undo.all()] == [False, False, False, True]
    undo.last.click()
    expect(page.locator(SLIDES)).to_have_count(6)
    expect(title_of(page, 1)).to_have_text("Deck de exemplo")
    expect(page.locator("#chat-log .act .undone")).to_have_count(1)
    assert [b.is_enabled() for b in undo.all()] == [False, False, True]

    # the export goes through the downloads capability
    page.click("#btn-export")
    page.click('[data-save="deck"]')
    expect(page.locator("#status")).to_contain_text("Salvo: deck-de-exemplo.html")
    saved = page.evaluate("window.__saved")
    assert len(saved) == 1 and saved[0]["filename"] == "deck-de-exemplo.html" and "Conclusão" in saved[0]["data"]
    page.click('[data-copy="kit"]')
    assert page.input_value("#copy-text").count('<section class="slide') == 6
    assert errors == []

    # in the exported deck, the presenter view shows Claude's title as text too
    page.set_content(saved[0]["data"])
    page.evaluate("window.open = () => null")  # the presenter in the page itself, not in a second window
    page.keyboard.type("2")
    page.keyboard.press("Enter")
    page.keyboard.press("p")
    expect(page.locator("#pv-notes h3")).to_have_text('Do Claude <img src=x onerror="window.__pwned = 1">')
    assert page.evaluate("window.__pwned") is None


def test_chat_leaves_when_the_person_refuses(page, artefato, errors):
    page.add_init_script(FAKE_CLAUDE + "window.__script = async () => { throw { code: 'not_granted', message: 'declined' }; };")
    page.goto(artefato)
    page.fill("#chat-input", "Encurte o título")
    page.click("#chat-send")
    expect(page.locator("#chat")).to_be_hidden()
    expect(page.locator("#chat-off")).to_have_text(
        "Sem a sua permissão, o chat com o Claude fica desligado nesta visita. O editor manual continua funcionando.")
    retype(page, title_of(page, 1), "Sem chat")
    expect(title_of(page, 1)).to_have_text("Sem chat")
    assert errors == []


def test_chat_stops_and_reports_a_failure(page, artefato, errors):
    page.add_init_script(FAKE_CLAUDE + """
window.__script = (input, opts) => new Promise((resolve, reject) => {
  if (input.at(-1).content.endsWith('limite')) return reject({ code: 'rate_limited', message: 'too many' });
  opts.signal.addEventListener('abort', () => reject({ code: 'cancelled', message: 'stopped' }));
});""")
    page.goto(artefato)
    page.fill("#chat-input", "demora")
    page.click("#chat-send")
    expect(page.locator("#chat-log .msg.claude .body")).to_have_text("Pensando…")
    expect(page.locator("#chat-send")).to_be_disabled()
    page.click("#chat-stop")
    expect(page.locator("#chat-send")).to_be_enabled()
    expect(page.locator("#chat-log .msg.claude")).to_have_count(0)
    expect(page.locator("#chat-log .msg.error")).to_have_count(0)  # a stop is not an error
    page.fill("#chat-input", "limite")
    page.click("#chat-send")
    expect(page.locator("#chat-log .msg.error .body")).to_contain_text("Tente de novo mais tarde")
    expect(page.locator("#chat")).to_be_visible()  # the chat stays: the person may try again
    assert errors == []


def test_no_download_here_falls_back_to_copy(page, artefato, errors):
    page.add_init_script("window.claude = { use: async () => null };")
    page.goto(artefato)
    expect(page.locator("#chat-off")).to_contain_text("não está disponível nesta visualização")
    page.click("#btn-export")
    page.click('[data-save="kit"]')
    expect(page.locator("#copy-label")).to_contain_text("deck-de-exemplo-slides.html")
    assert page.input_value("#copy-text").count('<section class="slide') == 5
    assert errors == []
