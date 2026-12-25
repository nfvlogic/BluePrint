<picture>
  <source media="(prefers-color-scheme: dark)" srcset="web/logo-dark.png">
  <img src="web/logo-light.png" alt="BluePrint. Understand software. Beyond the code.">
</picture>

**Understand any app, part by part: what every folder, file and function does, and how they connect.**

![BluePrint showing what a login function gives back, changes and uses, step by step](web/preview.png)

Open `web/index.html` in a desktop browser to try the examples. There is nothing to install.

- **Open anything.** Go from a folder to a file to a single function. Each one says in plain words what it does,
  and explains the technical terms it uses.
- **Switch between two views.** *Universe* is the map of circles inside circles. *Blueprint* stacks the app in layers, such
  as screens, server and data, with the connections between them. Scroll into a
  layer and it opens into all its files, and closer still each file opens into its functions. There you can also
  **follow an action**: pick a function and step through it, from the screen that calls it to the data it works with.
- **See how it works.** A function opens like a film: one bar for each line of code. The lit lines are its steps,
  and each one leads to the part it uses.
- **Read it line by line.** Keep going into a function and its bars turn into the real code, with a plain sentence above
  every line: "If `username` is empty or not set", "Saves the changes in the database". The panel shows the same.
- **Read what goes in and out.** What a function takes, what it gives back and when, which errors stop it, what it
  changes, and what it touches outside itself, such as the screen, a file or a database table. Click a line to see
  the code behind it.
- **See it used.** Real lines from the project's own tests show how the part is meant to be used.
- **Explore freely.** Move and zoom the map like a street map. The explanation follows, and opens whatever you have come
  close to. The arrow keys, `+` and `-` work too.
- **Follow the connections.** What uses a part is on the left, what it uses is on the right. Click one to go there.
- **Follow a click through a Flask app.** From a button, form or script on a page, to the function that answers it, to the
  database table it reads or changes, and to the check that tries it out.
- **Take the tour.** A few stops that show where the real work happens and what everything else leans on.
- **Know the popular Flask add-ons.** Flask-SQLAlchemy, Flask-Login and Flask-WTF get plain words too, and their parts are
  joined up: a page to its form, a guarded page to the login page, and one table to another.

Four projects are included, so you can try it right away: Flaskr, the small blog app from Flask's own tutorial, and
Flask, Express and Gin themselves.

## Use it on your own project

You need [uv](https://docs.astral.sh/uv/). The engine itself uses only Python's standard library.

On a Mac, double-click `BluePrint.app`. Keep it inside this folder; you can drag it to the Dock. It needs uv, and quitting it
stops BluePrint. You can also use the terminal:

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

## Code from other projects

`web/data.js` contains the source code of [Flask](https://github.com/pallets/flask) and its tutorial app (BSD-3-Clause),
[Express](https://github.com/expressjs/express) (MIT) and [Gin](https://github.com/gin-gonic/gin) (MIT), with their
licenses. Each belongs to its authors.
