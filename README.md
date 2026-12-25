<picture>
  <source media="(prefers-color-scheme: dark)" srcset="web/logo-dark.png">
  <img src="web/logo-light.png" alt="BluePrint. Understand software. Beyond the code.">
</picture>

**Understand any app, even if you don't code.** BluePrint reads an app's code and turns it into a map you can walk
through, with plain words beside every part. There is no AI in it, and none of the app's code is run.

## Universe: your whole app as one map

Every folder is a circle, with its files and functions inside it, and lines show what uses what. This is the first
screen you see.

![The whole Flask project as circles inside circles, with lines out to the packages it relies on](web/screens/universe-whole.png)

**Click any circle to fly into it.** Here is the folder that holds Flask itself: what uses it is on the left, what it
uses is on the right.

![Inside the src/flask folder: its files, with what uses them and what they use](web/screens/universe-folder.png)

**Keep going.** A large file opens into every function it holds.

![Inside app.py: the Flask class and all of its functions](web/screens/universe-file.png)

**Follow the connections.** One file of a blog app, and every page, table and package it touches.

![Inside blog.py: its functions, joined to pages, tables and other files](web/screens/universe-links.png)

**All the way down to one function.** What it takes, gives back and changes, in plain words, and its lines joined to
what they use.

![Inside the login function: its lines as bars, numbered connections, and what it takes and gives back](web/screens/universe.png)

- **Open anything.** Go from a folder to a file to a single function. Each says in plain words what it does, and
  explains the technical terms it uses.
- **Read it line by line.** Go into a function and you get the real code, with a plain sentence above most lines:
  "If `username` is empty or not set", "Saves the changes in the database".
- **Follow the connections.** What uses a part is on the left, what it uses is on the right.
- **Take the tour.** A few stops that show where the real work happens.

## Try it

You need [uv](https://docs.astral.sh/uv/), and git to open a repository link. The engine uses only Python's standard
library.

```bash
git clone https://github.com/nfvlogic/BluePrint
```

```bash
cd BluePrint
```

```bash
uv run python -m blueprint
```

BluePrint opens in your browser on a welcome screen. Choose a folder, or paste a repository link such as
`github.com/you/app`, and it maps the app.

![The welcome screen: paste a repository link or choose a folder](web/screens/welcome.png)

Just want to look around? Open `web/index.html` in a desktop browser. Four projects are already mapped, with nothing to
install: Flaskr (the blog app from Flask's tutorial), Flask, Express and Gin.

## Start high up: what can you do in this app?

**Features** shows what people can do as cards, each with a line saying what happens.

![Features: cards such as Create an account, Sign in and Delete a post](web/screens/features.png)

Pick one and play it through, from your click to what you see. Every step is explained in everyday words, with the line
of code it was read from. **One-page summary** puts the whole app on one sheet to print or save as a PDF.

![The Sign in story: step 3, checking the password, with its line of code](web/screens/story.png)

## See the app in layers

![The Blueprint view: the Flaskr example in three layers, Screens, Server and Data](web/screens/blueprint.png)

![An open layer: every file of the server, each with its functions](web/screens/layer.png)

**Blueprint** stacks screens, server and data, with the connections between them. Scroll into a layer to open it into
its files, or pick an action and step through it from the screen that calls it to the data it works with.

## Learn a Flask app

![Stop 3 of "Learn this app": a form, and the code that receives it](web/screens/learn.png)

**Learn this app** walks through a Flask app in up to five stops using its own code: how it starts, how a page reaches
the browser, what happens when a form is sent, where data is saved and how login protects a page. It looks for common
names such as `create_app` and `login_required`, so an app written differently may get fewer stops.

## What it works with

| Your app | The map and plain words | Feature cards |
|---|---|---|
| Flask | Yes, at its best, with the popular add-ons | Yes, with stories, plus **Learn this app** |
| Express, FastAPI | Yes | Yes, with shorter stories |
| Runs only in the browser (a game, a site) | Yes | The buttons on its pages |
| Django and other Python | Yes | Only buttons written into its pages |
| Go, Rust, Java, C, C++, C#, Ruby, PHP, Swift, Kotlin | Yes, read by pattern | Limited or none |
| A library | Yes | None: there is nothing to click |

## Your code stays yours

- Everything happens on your computer. Nothing is sent anywhere.
- Nothing in your project is changed, and none of its code is run.
- Files that usually hold passwords, such as `.env`, are listed but never read.
- A repository link is copied with git to a temporary folder, deleted once the map is made. A private repository works
  only if git on your computer can already reach it. Paste the plain address: links with a `?` and `git@` addresses
  aren't accepted yet.

Each app gets its own page, `pages/<name>.html`. Map it again after you change it; if nothing changed, it opens at once.
**The page holds the app's source code, so only share it if you would share the code.**

You can also name a folder directly:

```bash
uv run python -m blueprint path/to/your/project
```

On a Mac you can double-click `BluePrint.app` instead. Keep it inside this folder. It isn't signed with an Apple
developer account, so your Mac may block a downloaded copy.

## Where the explanations come from

There is no AI in it. BluePrint uses the authors' own words first: the README, the note at the top of a file, the comment
above a function. Where there are none, it works the answer out from the code: the name, the conditions, what is given
back and what is used. `isSafe` becomes "Tells whether it is safe". Every explanation says which of the two it is.

Every connection says how sure it is:

- **Certain:** the code names the exact part.
- **Likely:** it follows from something the code shows, such as `cart = Cart()` a few lines earlier.
- **Only the name matches:** one part has this name, but the code doesn't prove it's the one.

## How it's built

Plain Python and plain JavaScript, with no packages to install.

<details>
<summary>What each file does</summary>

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
| `web/overview.js` | "Features": the cards, the step-by-step stories and the one-page summary |
| `web/learn.js` | "Learn this app": the five-stop path through a Flask app |
| `web/layers.js` | The Blueprint view: which layer each part stands on, drawn as SVG |
| `web/dive.js` | Zooming and dragging in the Blueprint view, and opening a layer into its files and functions |

</details>

The map packs circles inside circles, and the camera flies along the smoothest path between two of them. It moves a
little, as if the code were alive, and the movement means something: a small light only travels along a connection that
exists, and in an open function it goes down the lines and sets off each step in order. **Hold still** stops all of it,
and nothing moves on a computer that is set to reduce motion.

To run the tests:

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
