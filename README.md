<picture>
  <source media="(prefers-color-scheme: dark)" srcset="web/logo-dark.png">
  <img src="web/logo-light.png" alt="BluePrint. Understand software. Beyond the code.">
</picture>

**Understand any app, part by part: what every folder, file and function does, and how they connect.**

![The Blueprint view: the Flaskr example in three layers, Screens, Server and Data](web/screens/blueprint.png)

BluePrint reads an app's code and turns it into a map you can walk through, with plain words beside every part.
There is no AI in it, and none of the app's code is run. To try the examples, open `web/index.html` in a desktop
browser. There is nothing to install.

## Open a folder or a repository

![The welcome screen: paste a repository link or choose a folder](web/screens/welcome.png)

## Features: the app in everyday words

**Features** shows what people can do in a web app as cards, such as create an account, sign in or delete a post. Pick
one and play it through step by step, from your click to what you see, then go to the code. **One-page summary** puts the whole app on one sheet to print or save as
a PDF. Features are recognised where the code answers a web address. An app that runs wholly in the browser, such as a game,
shows the buttons on its pages and what its authors say each part is for. A library shows neither, and unusual code can
be missed or named oddly.

## Security: a quick check while the map is made

**Security** sorts what a quick read of the code turned up into the ten areas of the
[OWASP Top 10 (2025)](https://owasp.org/Top10/2025/). Each finding says how serious it is, why it matters and how to fix
it, and jumps to the line. It looks for things such as database commands glued together from text, keys written in the
code, debug mode left on, unsafe ways of loading data and actions with no sign-in check.

It is a first look, not an audit. It can't show that an app is secure: it misses things, and some of what it points at
will be fine. It reads Python most closely and checks JavaScript, web pages and settings line by line. Known holes in
packages aren't looked up, because nothing is sent anywhere. A map you share carries its findings with it.

## Universe: every part, down to the line

![The Universe view on a login function: what it takes, gives back, changes and uses](web/screens/universe.png)

- **Open anything.** Go from a folder to a file to a single function. Each one says in plain words what it does,
  and explains the technical terms it uses.
- **Read it line by line.** Keep going into a function and its bars turn into the real code, with a plain sentence above
  most lines: "If `username` is empty or not set", "Saves the changes in the database".
- **Read what goes in and out.** What a function takes, what it gives back and when, which errors stop it, what it
  changes, and what it touches outside itself. Click a line to see the code behind it.
- **Follow the connections.** What uses a part is on the left, what it uses is on the right. Click one to go there.
- **See it used.** Real lines from the project's own tests show how the part is meant to be used.
- **Take the tour.** A few stops that show where the real work happens and what everything else leans on.

## Blueprint: the app in layers

![An open layer: every file of the server, each with its functions](web/screens/layer.png)

- **See the layers.** Screens, server and data, with the connections between them. A library gets front, middle and
  foundations instead.
- **Zoom in.** Scroll into a layer and it opens into all its files, grouped by folder. Click a file to fly to it.
- **Follow an action.** Pick a function and step through it, from the screen that calls it to the data it works with.

## Learn a Flask app

![Stop 3 of "Learn this app": a form, and the code that receives it](web/screens/learn.png)

**Learn this app** walks through a Flask app in up to five stops, using its own code: how it starts, how a page reaches
the browser, what happens when a form is sent, where data is saved, and how login protects a page. Each stop says why
Flask apps are usually built that way. It looks for common names such as `create_app` and `login_required`, so an app
written differently may get fewer stops.

BluePrint also knows the popular Flask add-ons. Flask-SQLAlchemy, Flask-Login and Flask-WTF get plain words too, and
their parts are joined up: a page to its form, a guarded page to the login page, and one table to another.

Four projects are included: Flaskr, the small blog app from Flask's own tutorial, and Flask, Express and Gin themselves.

## Use it on your own project

You need [uv](https://docs.astral.sh/uv/), and git to open a repository link. The engine itself uses only Python's
standard library.

On a Mac, double-click `BluePrint.app`. Keep it inside this folder; you can drag it to the Dock. It needs uv, and quitting it
stops BluePrint. The app isn't signed with an Apple developer account, so your Mac may block a downloaded copy.
You can always use the terminal:

```bash
uv run python -m blueprint
```

BluePrint opens in your browser on a welcome screen. Choose a folder, or paste a repository link such as
`github.com/you/app`, and it maps the app. You can also name a folder directly:

```bash
uv run python -m blueprint path/to/your/project
```

Each app gets its own page, `pages/<name>.html`. After you change the app, map it again to refresh the page. It all
happens on your computer: nothing is sent anywhere, nothing in your project is changed, and none of its code is run. A
repository link is copied with git to a temporary folder, which is deleted once the map is made. The page holds the
app's source code, so only share it if you would share the code.

Paste the plain address of a repository: links with a `?` in them and `git@` addresses aren't accepted yet. A private
repository works only if git on your computer can already reach it.

## Where the explanations come from

There is no AI in it. BluePrint uses the authors' own words first: the README, the note at the top of a file, the comment
above a function. Where there are none, it works the answer out from the code: the name, the conditions, what is given
back and what is used. `isSafe` becomes "Tells whether it is safe". Every explanation says which of the two it is.

Every connection says how sure it is:

- **Certain:** the code names the exact part.
- **Likely:** it follows from something the code shows, such as `cart = Cart()` a few lines earlier.
- **Only the name matches:** one part has this name, but the code doesn't prove it's the one.

## How it's built

| File | Job |
|---|---|
| `blueprint/project.py` | Reads the folder: its files, its services, and the pages its code opens by name |
| `blueprint/collector.py`, `imports.py`, `linker.py` | Python: full syntax trees, scopes, types and inheritance |
| `blueprint/flask.py` | Flask apps: web addresses, the links and forms that lead to them, and database tables |
| `blueprint/generic.py` | JavaScript, TypeScript, Go, Rust, Java, C, C++, C#, Ruby, PHP, Swift, Kotlin and more, read by pattern |
| `blueprint/behavior.py` | What a function takes, gives back, stops with, changes and touches |
| `blueprint/addons.py` | SQLAlchemy searches and tables, and WTForms forms, in plain words |
| `blueprint/lines.py`, `patterns.py` | What each line does: Python from its syntax tree, other languages by pattern |
| `blueprint/phrases.py`, `words.py`, `known.py` | Turns types, conditions and names into plain English |
| `blueprint/explain.py` | Puts each part into words, and picks its examples from the tests |
| `blueprint/page.py` | Writes a page for each app, or `web/data.js` for the four examples (`--output web/data.js`) |
| `blueprint/serve.py` | The welcome screen's small server: imports a folder or a repository, on this computer only |
| `web/app.js` | The map and the panel, in plain JavaScript on one canvas |
| `web/overview.js` | "Features": the features in everyday words, and the one-page summary |
| `blueprint/security.py` | The quick security check, sorted by the OWASP Top 10 |
| `web/security.js` | The Security view |
| `web/learn.js` | "Learn this app": the five-stop path through a Flask app |
| `web/layers.js` | The Blueprint view: which layer each part stands on, drawn as SVG |
| `web/dive.js` | Zooming and dragging in the Blueprint view, and opening a layer into its files and functions |

The map packs circles inside circles, and the camera flies along the smoothest path between two of them. It moves a
little, as if the code were alive, and the movement means something: a small light only travels along a connection that
exists, and in an open function it goes down the lines and sets off each step in order. **Hold still** stops all of it,
and nothing moves on a computer that is set to reduce motion.

```bash
uv run pytest
```

## What it can't do

- It sees only what the code shows. Parts that find each other while the program runs, through settings or names built
  on the fly, look unconnected.
- In Flask apps, an address that a script puts together is only followed when its start and its end are written in the
  code. A database table is a part of its own only when a `.sql` file, SQL inside Python code or a class describes it.
- Python is read exactly. Other languages are read by pattern, so an unusual style can hide a part or a connection.
- A database search written with SQLAlchemy only gets words when every step of it is known. Flask-RESTful's addresses are
  not read.
- The words above each line exist for Python, JavaScript, TypeScript, Go, SQL and web pages. They say what a line does, not
  why, and a line that has no simple wording just shows its code.
- When the conditions behind a result are too tangled to say in one sentence, BluePrint leaves them out instead of guessing.
- An explanation is only as good as the comments behind it. Old comments give old answers.
- Files that usually hold passwords are listed but never read. Copied-in code, such as `node_modules`, stays closed.
- It's made for a desktop screen.

## License

BluePrint is under the [MIT license](LICENSE).

## Code from other projects

`web/data.js` contains the source code of [Flask](https://github.com/pallets/flask) and its tutorial app (BSD-3-Clause),
[Express](https://github.com/expressjs/express) (MIT) and [Gin](https://github.com/gin-gonic/gin) (MIT), with their
licenses. Each belongs to its authors.
