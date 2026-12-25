"""Every test reads a small real project from disk, the way a user's project is read."""

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from blueprint.explain import Explainer, introduction, split_words, summary
from blueprint.known import WORDS
from blueprint.page import Page
from blueprint.project import load

SHOP = {
    "README.md": "# Shop\n\n[![badge](x.svg)](y)\n\nA small shop that sells tea. It keeps orders in a database.\n",
    "pyproject.toml": '[project]\nname = "shop"\n',
    ".env": "PASSWORD=hunter2\n",
    "docker-compose.yml": "services:\n  db:\n    image: postgres:16\n  web:\n    build: .\nvolumes:\n  data:\n",
    "shop/__init__.py": '"""Everything the shop needs to take an order."""\n',
    "shop/cart.py": '''"""Adds things up."""
import requests
import json

RATE = 0.2


class Cart:
    """Holds what one customer wants to buy."""

    def __init__(self):
        self.items = []

    def add_item(self, item):
        self.items.append(item)

    def total(self):
        """Add up the prices, with tax."""
        return with_tax(sum(self.items))


def with_tax(price):
    return price * (1 + RATE)
''',
    "shop/views.py": '''from flask import Flask, render_template

from shop.cart import Cart

app = Flask(__name__)


@app.route("/cart")
def show_cart():
    cart = Cart()
    cart.add_item(3)
    return render_template("cart.html", total=cart.total())
''',
    "shop/templates/cart.html": "<title>Your cart</title>{{ total }}\n",
    "web/cart.js": """import { money } from './money.js'

// Draws the cart on the page.
export function drawCart (cart) {
  const text = "{ not a brace"
  return money(cart.total)
}

export class Panel extends Base {
  /** Opens the panel. */
  open () { return drawCart(this.cart) }
}

fetch("https://api.stripe.com/v1/charges")
""",
    "web/money.js": "export const money = (amount) => `$${amount}`\n",
    "server/main.go": """// Package main runs the server.
package main

import "fmt"

// Server answers requests.
type Server struct{ name string }

// Start opens the door.
func (s *Server) Start() { fmt.Println(greet(s.name)) }

func greet(name string) string { return "hi " + name }

func main() { s := &Server{}; s.Start() }
""",
    "tests/test_cart.py": "from shop.cart import Cart\n\n\ndef test_total_is_zero():\n    assert Cart().total() == 0\n",
    "tests/cart.test.js": "import { money } from '../web/money.js'\nit('shows \"money\" (all)', () => { money(1) })\n",
}


@pytest.fixture
def shop(tmp_path: Path) -> Path:
    for name, text in SHOP.items():
        path = tmp_path / "shop" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    return tmp_path / "shop"


@pytest.fixture
def page(shop: Path) -> dict:
    return Page(load(shop)).build()


def links(root: Path) -> dict[tuple[str, str], str]:
    return {(e.src, e.dst): str(e.confidence) for e in load(root).edges}


def says(page: dict, name: str, kind: str | None = None) -> str:
    return next(p[5] for p in page["parts"] if p[2] == name and kind in (None, p[1]))


# --- what is found -----------------------------------------------------------------------------


def test_finds_every_part_and_where_it_starts_and_ends(shop):
    parts = {s.id: (str(s.kind), s.start_line, s.end_line) for s in load(shop).symbols.values()}
    assert parts["shop/cart.py::Cart"] == ("class", 8, 19)
    assert parts["shop/cart.py::Cart.total"] == ("method", 17, 19)
    assert parts["web/cart.js::drawCart"] == ("function", 4, 7)  # the brace in the text doesn't confuse it
    assert parts["web/cart.js::Panel.open"] == ("method", 11, 11)
    assert parts["server/main.go::Server.Start"][0] == "method"
    assert parts["tests/cart.test.js::shows \"money\" (all)"][0] == "test"
    assert parts["docker-compose.yml::db"][0] == "service"
    assert "docker-compose.yml::data" not in parts


def test_connects_parts_and_says_how_sure_it_is(shop):
    found = links(shop)
    assert found["shop/cart.py::Cart.total", "shop/cart.py::with_tax"] == "confirmed"
    assert found["shop/views.py::show_cart", "shop/cart.py::Cart"] == "confirmed"
    assert found["shop/views.py::show_cart", "shop/cart.py::Cart.total"] == "inferred"  # follows from `cart = Cart()`
    assert found["web/cart.js::drawCart", "web/money.js::money"] == "confirmed"
    assert found["web/cart.js::Panel.open", "web/cart.js::drawCart"] == "inferred"
    assert found["server/main.go::main", "server/main.go::Server.Start"] == "inferred"
    assert ("shop/views.py::show_cart", "shop/templates/cart.html") in found


def test_every_link_points_at_a_line_that_names_the_part(page):
    ids = {i: p for i, p in enumerate(page["parts"])}
    for a, b, line, rule in page["links"]:
        file = a
        while ids[file][1] != "file":
            file = ids[file][0]
        text = page["text"][file].split("\n")[line - 1]
        assert re.sub(r"\.\w+$", "", ids[b][2]) in text, (ids[a], ids[b], text)
        assert page["rules"][rule][1] in ("confirmed", "inferred", "possible") and page["rules"][rule][2]


def test_outside_packages_and_services(page):
    outside = {p[2]: p for p in page["parts"] if page["parts"][p[0]][1] == "outside" and p[0] >= 0}
    assert set(outside) == {"requests", "flask", "api.stripe.com"}  # `json` and `fmt` come with the language
    assert outside["api.stripe.com"][1] == "address"


# --- what is said about it ---------------------------------------------------------------------


def test_explains_with_the_authors_words_first(page):
    assert says(page, "shop", "project") == "A small shop that sells tea. It keeps orders in a database."
    assert says(page, "shop", "folder") == "Everything the shop needs to take an order."
    assert says(page, "cart.py") == "Adds things up."
    assert says(page, "drawCart") == "Draws the cart on the page."
    assert says(page, "open") == "Opens the panel."
    assert says(page, "Start") == "Start opens the door."


def test_works_out_what_has_no_words(page):
    assert says(page, "add_item") == "Adds the item to `self.items`."
    assert says(page, "with_tax").endswith("Gives back `price * (1 + RATE)`.")
    assert says(page, "RATE") == "Holds `0.2`."
    assert says(page, "show_cart") == "Answers requests to `/cart`."
    assert says(page, "test_total_is_zero") == "Checks total is zero."
    assert says(page, "cart.html") == "The page shown at `/cart`, titled “Your cart”."
    assert says(page, "db") == "A PostgreSQL database. Starts the ready-made `postgres:16` image."
    assert all(p[5] for p in page["parts"])  # nothing is left without an explanation


def test_never_reads_or_shows_secrets(shop, page):
    assert ".env" not in load(shop).texts
    assert "hunter2" not in json.dumps(page)
    assert says(page, ".env") == "Usually holds passwords or keys, so BluePrint doesn't read it."


@pytest.mark.parametrize(("note", "expected"), [
    ("Send a response.\n\nExamples:\n\n    res.send('x')", "Send a response."),
    ("Load the file.\n\n:param path: where it is\n@return text", "Load the file."),
    ("Prints the page on ``<stdout>`` and exits.", "Prints the page on `<stdout>` and exits."),
    ("See :meth:`app.run <flask.Flask.run>` for more words.", "See `app.run` for more words."),
    ("Copyright 2020 The Authors", ""), ("eslint-disable no-console", ""), ("TODO: explain this", ""),
    ("--- the parts ------", ""), ("CONTEXT CREATION", ""), ("http.createServer(app.callback())", ""), ("", ""),
])
def test_keeps_the_explaining_part_of_a_comment(note, expected):
    assert summary(note) == expected


def test_introduction_skips_badges_menus_and_news():
    assert introduction("# X\n\n- [Docs](a)\n- [Chat](b)\n\n## Now available\n\nVersion 9 is out today.\n\n## About\n\nX turns tea into code.\n") == "X turns tea into code."


def test_reads_names_as_words():
    assert split_words("getHTTPResponse") == ["get", "HTTP", "response"]
    assert split_words("load_dotenv2") == ["load", "dotenv", "2"]


def test_words_to_know_are_explained_without_repeating_themselves():
    for word, meaning in WORDS.items():
        assert meaning.endswith("."), word


# --- any folder, safely ------------------------------------------------------------------------


def test_reads_git_projects_the_way_git_does(shop):
    (shop / ".gitignore").write_text("build/\n")
    (shop / "build").mkdir()
    (shop / "build" / "out.js").write_text("made()")
    assert "build/out.js" in load(shop).files  # a plain folder has no rules
    subprocess.run(["git", "init", "-q", shop], check=True)
    assert "build/out.js" not in load(shop).files


def test_runs_nothing_that_belongs_to_the_project(shop, tmp_path):
    trap = tmp_path / "ran"
    (shop / "setup.py").write_text(f"open({str(trap)!r}, 'w')\n")
    subprocess.run(["git", "init", "-q", shop], check=True)
    script = tmp_path / "trap.sh"
    script.write_text(f"#!/bin/sh\ntouch {trap}\n")
    script.chmod(0o755)
    subprocess.run(["git", "-C", shop, "config", "core.fsmonitor", script], check=True)
    before = {p: p.stat().st_mtime_ns for p in shop.rglob("*") if p.is_file()}
    Page(load(shop)).build()
    assert not trap.exists()
    assert before == {p: p.stat().st_mtime_ns for p in shop.rglob("*") if p.is_file()}


def test_leaves_out_links_and_survives_odd_files(shop, tmp_path):
    (tmp_path / "private.txt").write_text("not yours")
    (shop / "link.txt").symlink_to(tmp_path / "private.txt")
    (shop / "broken.py").write_text("def (:\n")
    (shop / "picture.png").write_bytes(b"\x89PNG\0\0")
    (shop / "empty.py").write_text("")
    (shop / "odd.js").write_text("function a({ b = /[{]/ }) { return `${b}` }\n}}}((")
    project = load(shop)
    assert "link.txt" not in project.files
    explain = Explainer(project)
    assert explain.file("picture.png")[0] == "A picture."
    assert explain.file("empty.py")[0] == "An empty file."
    assert all(explain.file(f)[0] for f in project.files)


def test_copied_code_stays_closed(shop):
    (shop / "node_modules" / "left").mkdir(parents=True)
    (shop / "vendor").mkdir()
    (shop / "vendor" / "big.js").write_text("function big () {}")
    project = load(shop)
    assert not any(s.file.startswith("vendor/") for s in project.symbols.values())
    assert "node_modules" not in "".join(project.files)


def test_the_tour_only_visits_real_places(page):
    assert page["tour"][0][0] == 0
    assert all(0 <= i < len(page["parts"]) and why for i, why in page["tour"])


def test_the_page_can_be_opened_from_disk(shop, tmp_path):
    (shop / "web" / "end.js").write_text('const end = "</script>"\n')
    out = tmp_path / "data.js"
    subprocess.run([sys.executable, "-m", "blueprint", shop, "--output", out], check=True, capture_output=True)
    text = out.read_text()
    assert text.startswith("window.BLUEPRINT={") and "</script>" not in text
    data = json.loads(text.removeprefix("window.BLUEPRINT=").rstrip(";\n"))
    assert data["projects"][0]["name"] == "shop" and data["words"]
