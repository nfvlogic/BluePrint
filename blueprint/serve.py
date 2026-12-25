"""The app: a welcome screen on this computer, where a folder or a repository is picked and then mapped.

It listens on this computer only. A page from somewhere else can't ask it for anything: every request has to name this
computer as its host, and an import also needs the secret that is only written into the welcome screen.
"""

from __future__ import annotations

import html
import json
import os
import re
import secrets
import subprocess
import sys
import tempfile
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, unquote

from .page import PAGES, WEB, alone, write

PORT = 8421
_REPOSITORY = re.compile(r"^(?:https://)?((?:github\.com|gitlab\.com|bitbucket\.org|codeberg\.org)/[\w.~/-]+?|[\w.-]+\.\w+/[\w.~/-]+?\.git)/?$")
_FILES = {"/logo.png": "image/png", "/logo-light.png": "image/png", "/welcome.jpg": "image/jpeg", "/style.css": "text/css; charset=utf-8"}
_CHOOSE = 'POSIX path of (choose folder with prompt "Which app do you want to explore?")'
_busy = threading.Lock()  # one app is mapped at a time


def repository(source: str) -> str | None:
    """The web address of a repository, or nothing when this is not one."""
    found = _REPOSITORY.match(source.strip())
    if not found or ".." in found[1]:
        return None
    address = re.sub(r"^(github\.com/[^/]+/[^/]+)/(?:tree|blob)/.*", r"\1", found[1])  # a link to a page inside it
    return "https://" + address


def clone(address: str, into: Path) -> Path:
    """Copy the latest version of a repository. Nothing in it is run."""
    folder = into / re.sub(r"\.git$", "", address.rsplit("/", 1)[-1])
    command = ["git", "-c", "core.hooksPath=/dev/null", "-c", "protocol.ext.allow=never", "clone", "--depth", "1", "--quiet", "--", address, str(folder)]
    try:
        done = subprocess.run(command, env=os.environ | {"GIT_TERMINAL_PROMPT": "0"}, stdin=subprocess.DEVNULL, capture_output=True, timeout=300)
    except FileNotFoundError:
        raise ValueError("Git isn't installed, so a repository can't be copied. Choose a folder instead.") from None
    except subprocess.TimeoutExpired:
        raise ValueError("Copying that repository took too long.") from None
    if done.returncode:
        raise ValueError("That repository couldn't be copied. Check the link, and that you are allowed to see it.")
    return folder


def chosen() -> str:
    """Let the person point at a folder. An empty answer when they cancel."""
    if sys.platform != "darwin":
        raise ValueError("Type or paste the folder's path in the box.")
    done = subprocess.run(["osascript", "-e", "tell application (path to frontmost application as text)", "-e", "activate", "-e", _CHOOSE, "-e", "end tell"], capture_output=True, text=True)
    return "" if done.returncode else done.stdout.strip()


def mapped(source: str) -> str:
    """Map a folder or a repository, and say where its page is."""
    with tempfile.TemporaryDirectory() as room:
        if address := repository(source):
            root = clone(address, Path(room))
        else:
            root = Path(source.strip().strip("'\"")).expanduser()
            if not source.strip() or not root.is_dir():
                raise ValueError("That is not a folder or a repository link.")
            if root.resolve() in (Path.home().resolve(), Path(root.resolve().anchor)):
                raise ValueError("That folder holds everything on your computer. Pick the folder of one app.")
        page, _ = write([root])
    return "/pages/" + quote(page.name)


def current(page: Path) -> str:
    """A saved map, shown with the app as it is today, however long ago it was made."""
    text = page.read_text("utf-8")
    data = re.search(r"<script>(window\.BLUEPRINT=.*?;\n)</script>", text, re.S)
    return alone(data[1]) if data else text


def welcome(secret: str) -> str:
    made = sorted(PAGES.glob("*.html"), key=lambda p: -p.stat().st_mtime)[:6]
    recent = "".join(f'<a href="/pages/{quote(p.name)}">{html.escape(p.stem)}</a>' for p in made)
    page = (WEB / "welcome.html").read_text("utf-8")
    return page.replace("{secret}", secret).replace("{recent}", f"<p><small>Recent</small>{recent}</p>" if recent else "")


class Handler(BaseHTTPRequestHandler):
    secret = ""

    def log_message(self, *args) -> None:
        pass

    def send(self, body: str | bytes, kind: str = "text/html; charset=utf-8", status: int = 200) -> None:
        body = body.encode() if isinstance(body, str) else body
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(body)

    def local(self) -> bool:
        port = self.server.server_address[1]
        return self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}")

    def do_GET(self) -> None:
        path = unquote(self.path.split("?")[0])
        if not self.local():
            self.send("Not allowed.", status=403)
        elif path == "/":
            self.send(welcome(self.secret))
        elif path in _FILES:
            self.send((WEB / path[1:]).read_bytes(), _FILES[path])
        elif page := next((p for p in PAGES.glob("*.html") if path == f"/pages/{p.name}"), None):
            self.send(current(page))
        else:
            self.send("Not found.", status=404)

    def do_POST(self) -> None:
        def answer(status: int = 200, **said: str) -> None:
            self.send(json.dumps(said), "application/json", status)

        if not self.local() or not secrets.compare_digest(self.headers.get("X-BluePrint", "").encode(), self.secret.encode()):
            return answer(403, error="This window is out of date. Reload it and try again.")
        if not _busy.acquire(blocking=False):
            return answer(409, error="Another app is still being mapped.")
        try:
            asked = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 10_000)) or b"{}")
            if self.path == "/choose":
                return answer(folder=chosen())
            if self.path != "/import":
                return answer(404, error="Not found.")
            answer(page=mapped(str(asked.get("source", ""))))
        except ValueError as problem:
            answer(400, error=str(problem))
        except Exception as problem:  # someone else's code can surprise the reader; say so and stay open
            print(f"Mapping failed: {problem!r}", file=sys.stderr)
            answer(500, error="Something in that app couldn't be read.")
        finally:
            _busy.release()


def serve(show: bool = True) -> None:
    Handler.secret = secrets.token_urlsafe(24)
    try:
        server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    except OSError:
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    address = f"http://127.0.0.1:{server.server_address[1]}/"
    print(f"BluePrint is open at {address}\nKeep this window open while you use it. Press Ctrl+C to stop.", flush=True)
    if show:
        webbrowser.open(address)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
