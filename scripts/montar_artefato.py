"""Monta a página do artefato (artefato/index.html) a partir de artefato/pagina.html e do modelo de projeto.

Uso: python scripts/montar_artefato.py            escreve artefato/index.html
     python scripts/montar_artefato.py --check    só confere: sai com 1 se o index.html está diferente do que sairia

A página é escrita à mão em artefato/pagina.html. Este script põe nela os arquivos do deck que o modelo de projeto já
tem (deck_studio/templates/project/deck/src): a casca, o CSS, o motor e os componentes. Assim o deck que a página
mostra e exporta é o mesmo que o deck/build.py monta, e uma mudança no modelo chega à página por aqui. O index.html é
gerado e não se edita. Só a biblioteca padrão.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from deck_studio.templates import UI  # noqa: E402  (standard library only)

SRC = ROOT / "deck_studio" / "templates" / "project" / "deck" / "src"
PAGE = ROOT / "artefato" / "pagina.html"
OUT = ROOT / "artefato" / "index.html"
# the deck's three faces, the same link the page itself carries: deck/build.py embeds them from fonts.css (235 KB of
# base64), which is too heavy to carry in a page; without a network the exported deck falls back to the system's fonts
FONTS = ('<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Atkinson+Hyperlegible+Next:ital,'
         'wght@0,400;0,700;1,400&family=Bricolage+Grotesque:opsz,wght@12..96,650;12..96,700&family=IBM+Plex+Mono:'
         'wght@400;500&display=swap">')
NOTE = "<!-- Gerado por scripts/montar_artefato.py a partir de artefato/pagina.html e do modelo de projeto. Não edite. -->"


def read(path):
    return path.read_bytes().decode("utf-8").replace("\r\n", "\n")  # one output whatever the checkout's line ends


def in_script(js):
    """JavaScript that can sit in a <script> element, as deck/build.py writes it."""
    return re.sub(r"</(script)", r"<\\/\1", js, flags=re.I)


def build():
    comps = "".join(read(f) + "\n" for f in sorted((SRC / "components").glob("*.js")))
    kit = {
        # as deck/build.py joins them, less fonts.css
        "css": read(SRC / "deck.css") + "".join("\n" + read(f) for f in sorted((SRC / "components").glob("*.css"))),
        "js": in_script(comps + read(SRC / "engine.js") + "\nstartDeck(COMPONENTS, {});\n"),
        "shell": read(SRC / "shell.html").replace("<style>", FONTS + "\n<style>", 1),
        "ui": {k: list(v) for k, v in UI.items()},  # [pt-BR, English], as fill_template picks them
    }
    # the editor draws the components with the Portuguese words; the exported deck gets its own language's
    live = in_script(re.sub(r"\{\{([A-Z_]+)\}\}", lambda m: UI[m[1]][0], comps))
    if "<!--" in live:
        sys.exit("a component has '<!--' in it: it cannot sit in the page's <script> as it is")
    parts = {"/*__KIT__*/": json.dumps(kit, ensure_ascii=False).replace("<", "\\u003c"), "/*__COMPONENTES__*/": live}
    page = read(PAGE)
    for mark in parts:
        if page.count(mark) != 1:
            sys.exit(f"artefato/pagina.html must have {mark} exactly once")
    page = re.sub("|".join(map(re.escape, parts)), lambda m: parts[m[0]], page)  # one pass, as deck/build.py fills
    return page.replace("<!DOCTYPE html>\n", f"<!DOCTYPE html>\n{NOTE}\n", 1)


def main(check):
    want = build()
    if check:
        ok = OUT.is_file() and read(OUT) == want
        print("artefato/index.html em dia" if ok else "artefato/index.html desatualizado: rode scripts/montar_artefato.py")
        return ok
    OUT.write_bytes(want.encode("utf-8"))
    print(f"artefato/index.html montado: {len(want.encode('utf-8')) / 1024:.0f} KB")
    return True


if __name__ == "__main__":
    sys.exit(0 if main("--check" in sys.argv[1:]) else 1)
