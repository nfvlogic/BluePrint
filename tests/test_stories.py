"""What each feature is said to do. A sentence that is wrong is worse than none, so these check both."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from blueprint.page import WEB, mapped

_JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/A/Helpers/jsc"
ENGINE = shutil.which("node") or (_JSC if Path(_JSC).exists() else None)

# Enough of a browser for the page's scripts to load: anything asked of it answers with more of the same.
BROWSER = """
const any = () => new Proxy(function () {}, {
  get: (t, k) => (k === Symbol.toPrimitive ? () => 0 : k === Symbol.iterator ? function* () {} : k in t ? t[k] : (t[k] = any())),
  set: (t, k, v) => { t[k] = v; return true; }, apply: () => any(), construct: () => any() });
for (const name of ["document", "addEventListener", "matchMedia", "requestAnimationFrame", "cancelAnimationFrame", "ResizeObserver",
  "getComputedStyle", "localStorage", "Path2D", "Image", "setTimeout", "clearTimeout", "setInterval", "clearInterval",
  "scrollTo", "getSelection"]) globalThis[name] = any();
globalThis.window = globalThis;
globalThis.devicePixelRatio = 1;
globalThis.innerWidth = 1200;
globalThis.innerHeight = 800;
globalThis.performance = { now: () => 0 };
globalThis.location = { hash: "", pathname: "" };
"""
TELL = """
const said = features().flatMap((f) => f.by.map((h) => ({ title: f.title, kind: f.kind, address: h.address,
  tale: tale(h).join(" ").replace(/<\\/?b>/g, ""), stops: h.story ? h.story.says : [] })));
(typeof process === "undefined" ? print : (text) => process.stdout.write(text))(JSON.stringify(said));
"""

FLASK = {
    "app.py": '''from flask import Flask, flash, redirect, render_template, request, session, url_for
from flask_login import login_required

app = Flask(__name__)


@app.route("/notes/new", methods=["GET", "POST"])
@login_required
def create():
    if request.method == "POST":
        if not request.form["title"]:
            flash("A title is required.")
        else:
            db.execute("INSERT INTO note (title, author_id) VALUES (?, ?)", (request.form["title"], 1))
            db.commit()
            flash("Your note was saved!")
            session["last_note"] = request.form["title"]
            return redirect(url_for("home"))
    return render_template("new.html")


@app.route("/")
def home():
    return render_template("home.html")
''',
    "templates/home.html": "<h1>Notes</h1><a href=\"{{ url_for('create') }}\">Write one</a>",
    "templates/new.html": '<h1>New note</h1><form method="post"><label for="title">Title</label><input name="title" id="title"><button>Save</button></form>',
}

DJANGO = {
    "manage.py": "",
    "books/__init__.py": "",
    "books/urls.py": '''from django.urls import path

from .views import BookCreate, index

urlpatterns = [path("", index, name="index"), path("add/", BookCreate.as_view(), name="add")]
''',
    "books/models.py": '''from django.db import models


class Book(models.Model):
    title = models.CharField(max_length=100)
    author = models.CharField(max_length=100)
''',
    "books/views.py": '''from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import render
from django.views.generic import CreateView

from .models import Book


def index(request):
    return render(request, "books/index.html", {"books": Book.objects.all()})


class BookCreate(LoginRequiredMixin, CreateView):
    model = Book
    fields = ["title", "author"]
    success_url = "/"
''',
    "books/templates/books/index.html": "{% block title %}All books{% endblock %}<a href=\"{% url 'add' %}\">Add a book</a>",
    "books/templates/books/book_form.html": '{% block title %}A new book{% endblock %}<form method="post">{{ form.as_p }}<input type="submit" value="Add it"></form>',
}

NODE = {
    "package.json": '{"name": "shop", "dependencies": {"express": "^4", "mongoose": "^8"}}',
    "app.js": """const express = require('express')
const requireLogin = require('./auth')
const items = require('./routes/items')
const app = express()
app.get('/auth/google', passport.authenticate('google'))
app.use('/items', requireLogin, items)
""",
    "auth.js": "module.exports = (req, res, next) => next()\n",
    "models.js": """const mongoose = require('mongoose')
const User = mongoose.model('User', new mongoose.Schema({ email: String }))
const Item = mongoose.model('Item', new mongoose.Schema({ name: String, price: Number }))
module.exports = { User, Item }
""",
    "routes/items.js": """const router = require('express').Router()
const { Item } = require('../models')
router.post(
  '/',
  async (req, res) => {
    if (!req.body.name) return res.status(400).json({ message: 'A name is required' })
    await Item.create({ name: req.body.name })
    res.status(201).json({ message: 'Item created' })
  })
router.route('/:id').delete(async (req, res) => { await Item.deleteOne({ _id: req.params.id }); res.sendStatus(204) })
module.exports = router
""",
    "client/api.js": "import axios from 'axios'\nconst api = axios.create()\napi.get('/items')\n",
}


def build(tmp_path: Path, files: dict[str, str]) -> Path:
    for name, text in files.items():
        path = tmp_path / "app" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    return tmp_path / "app"


def stories(root: Path) -> dict[str, dict]:
    """Each address and its verbs, with what was read about it."""
    return {f"{'+'.join(s['v'])} {s['a']}": s for s in mapped([root])[1][0]["stories"].values()}


def told(tmp_path: Path, root: Path) -> list[dict]:
    """The sentences the Features view makes, by running the page's own scripts."""
    if not ENGINE:
        pytest.skip("no JavaScript engine to run the page's scripts with")
    scripts = [BROWSER, mapped([root])[0], *((WEB / name).read_text("utf-8") for name in ("layers.js", "dive.js", "overview.js", "learn.js", "app.js")), TELL]
    path = tmp_path / "told.js"
    path.write_text("\n".join(scripts), "utf-8")
    done = subprocess.run([ENGINE, str(path)], capture_output=True, text=True, check=False)
    assert not done.returncode, done.stderr or done.stdout
    return json.loads(done.stdout)


def feature(said: list[dict], title: str) -> dict:
    return next((f for f in said if f["title"] == title), None) or pytest.fail(f"no feature called {title!r} in {[f['title'] for f in said]}")


def test_flask_story_uses_the_pages_own_words(tmp_path: Path):
    root = build(tmp_path, FLASK)
    story = stories(root)["GET+POST /notes/new"]
    assert (story["page"], story["button"], story["g"], story["to"]) == ("New note", "Save", True, "Notes")
    assert story["fields"] == [["title", "Title", "text"]]
    said = feature(told(tmp_path, root), "Create a note")
    assert said["tale"].startswith("You need to be signed in. On Notes, you choose Write one.")
    assert "fill in Title, and press Save" in said["tale"]


def test_good_news_is_not_listed_as_a_problem(tmp_path: Path):
    assert stories(build(tmp_path, FLASK))["GET+POST /notes/new"]["says"] == ["A title is required."]


def test_a_note_kept_in_the_session_is_not_signing_in(tmp_path: Path):
    said = feature(told(tmp_path, build(tmp_path, FLASK)), "Create a note")
    assert "remembers that you're signed in" not in said["tale"]


def test_django_class_views(tmp_path: Path):
    root = build(tmp_path, DJANGO)
    story = stories(root)["GET+POST /add/"]
    assert (story["page"], story["button"], story["g"], story["to"]) == ("A new book", "Add it", True, "All books")
    assert [label for _, label, _ in story["fields"]] == ["Title", "Author"]
    assert "A new book is saved." in feature(told(tmp_path, root), "Create a book")["tale"]


def test_express_sign_in_check_put_in_front_of_a_router(tmp_path: Path):
    found = stories(build(tmp_path, NODE))
    assert found["POST /items"]["g"] and found["DELETE /items/<id>"]["g"]
    assert not found["GET /auth/google"]["g"]  # signing in is not a check that you are signed in


def test_express_keeps_each_models_own_details(tmp_path: Path):
    story = stories(build(tmp_path, NODE))["POST /items"]
    assert story["keeps"] == {"Item": ["name", "price"]}
    assert story["says"] == ["A name is required"]


def test_express_chained_address_and_front_end_calls(tmp_path: Path):
    said = told(tmp_path, build(tmp_path, NODE))
    assert "The item is deleted." in feature(said, "Delete an item")["tale"]
    assert feature(said, "Sign in with Google")
    assert all(f["address"] != "/items" or f["title"] == "Create an item" for f in said)  # `api.get` only asks


def test_weak_entries_are_named_or_left_out(tmp_path: Path):
    files = dict(FLASK)
    files["app.py"] += '''

@app.route("/follow/<username>", methods=["POST"])
@login_required
def follow(username):
    return redirect(url_for("home"))


@app.route("/callback")
def callback():
    return ""
'''
    said = told(tmp_path, build(tmp_path, files))
    assert feature(said, "Follow a user")["kind"] == "edit"
    assert next(f for f in said if f["address"] == "/callback")["kind"] == "data"  # nothing to say, so not listed


def test_a_form_left_open_does_not_hang(tmp_path: Path):
    files = dict(FLASK)
    files["templates/top.html"] = "<form method='post'><a href='/'>Home</a>" + "<% x %>\n" * 60
    files["templates/start.html"] = "<form " + "<% x %> " * 60
    assert stories(build(tmp_path, files))  # the other half of such a form is in another file
