"""The example project's engines (exemplo-nexus-go, English and Portuguese) treat a slide's part and title as text:
the header and the presenter view never turn them into markup."""
from pathlib import Path

import pytest

DECK = Path(__file__).resolve().parents[2] / "plugin" / "plugins" / "deck-studio" / "templates" / "exemplo-nexus-go" / "deck"
ORIGIN = "http://127.0.0.1:9"  # never reached: the route below answers every request
PART = "<img src=x onerror='window.__pwned = 1'>"
SLIDES = f"""<section class="slide" id="s01" data-part="{PART.replace("'", '&#39;')}">
<h2 class="title">&lt;img src=x onerror="window.__pwned = 1"&gt;</h2><aside class="notes"><p>nota</p></aside></section>
<section class="slide" id="s02"><h2 class="title">Dois</h2></section>"""


@pytest.mark.parametrize("src", ["src", "src-pt"])
def test_a_hostile_part_and_title_stay_text_in_the_header_and_the_presenter_view(page, src):
    shell = (DECK / src / "shell.html").read_text(encoding="utf-8")
    html = (shell.replace("<!--__SLIDES__-->", SLIDES)
            .replace("<script>window.NX_DATA=/*__DATA__*/;window.NX_MATH=/*__MATH__*/;</script>", "")
            .replace("<script>/*__JS__*/</script>",
                     "<script type=module>import { startDeck } from '/engine.js'; startDeck({}, {}); window.__ready = 1;</script>"))
    files = {"/": (html, "text/html"), "/engine.js": ((DECK / src / "engine.js").read_text(encoding="utf-8"), "text/javascript")}

    def serve(route):
        path = route.request.url[len(ORIGIN):]
        if path in files:
            route.fulfill(body=files[path][0], content_type=files[path][1])
        else:
            route.fulfill(status=404, body="")  # the hostile <img src=x> fails, so its onerror would run
    page.route(f"{ORIGIN}/**", serve)
    page.goto(f"{ORIGIN}/")
    page.wait_for_function("window.__ready === 1")

    first = page.locator("section.slide").first
    assert first.locator(".hd > .part").text_content() == PART
    assert first.locator(".hd img").count() == 0
    with page.expect_popup() as opened:  # P opens the presenter view in its own window
        page.keyboard.press("p")
    pv = opened.value
    pv.wait_for_selector("#pv-notes h3")
    assert pv.locator("#pv-notes h3").text_content() == '<img src=x onerror="window.__pwned = 1">'
    assert pv.locator("#pv-notes img").count() == 0
    page.wait_for_timeout(300)  # time for a broken image's onerror, had one been made
    assert page.evaluate("window.__pwned") is None
    assert pv.evaluate("window.__pwned") is None
