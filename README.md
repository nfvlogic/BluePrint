<p align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="web/logo-dark.png">
  <img src="web/logo-light.png" alt="BluePrint. Understand software. Beyond the code." width="620">
</picture>
</p>

<h3 align="center">See how any app works.</h3>

<p align="center">BluePrint reads an app's code and draws it as a map you can fly through,<br>with plain words beside every part. No AI, and none of the app's code is run.</p>

<p align="center">
<img src="web/badges/python.svg" alt="python 3.12+">
<img src="web/badges/dependencies.svg" alt="no dependencies">
<img src="web/badges/ai.svg" alt="no AI">
<img src="web/badges/tested.svg" alt="tested on macOS">
<img src="web/badges/license.svg" alt="MIT license">
<a href="https://github.com/nfvlogic/BluePrint/actions/workflows/tests.yml"><img src="https://github.com/nfvlogic/BluePrint/actions/workflows/tests.yml/badge.svg" alt="tests" height="22"></a>
</p>

<p align="center">
<img src="web/badges/tag-flask.svg" alt="flask">
<img src="web/badges/tag-python.svg" alt="python">
<img src="web/badges/tag-javascript.svg" alt="javascript">
<img src="web/badges/tag-code-visualization.svg" alt="code-visualization">
<img src="web/badges/tag-developer-tools.svg" alt="developer-tools">
<img src="web/badges/tag-learning.svg" alt="learning">
</p>

<p align="center">
<a href="#1-open-an-app"><b>Get started</b></a> ·
<a href="#2-explore-the-map"><b>The map</b></a> ·
<a href="#3-see-it-in-layers"><b>Layers</b></a> ·
<a href="#4-see-what-people-can-do"><b>Features</b></a> ·
<a href="#what-it-works-with"><b>What it works with</b></a>
</p>

<p align="center">
<img src="web/trailer.gif" alt="BluePrint trailer: the whole app as one map, flying into folders and files, the layers opening, and a sign-in feature played step by step" width="960">
<br>
<a href="web/trailer.mp4?raw=true"><b>⬇ Download the trailer with sound (MP4, 8 MB)</b></a>
</p>

---

## How it works

1. **Open an app** on the welcome screen.
2. **Explore the map** of the whole app, and fly into any part of it.
3. **See it in layers**, from the screens down to the data.
4. **See what people can do** in it, step by step.

## 1. Open an app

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

BluePrint opens in your browser on the welcome screen. Choose a folder, or paste a repository link such as
`github.com/you/app`. BluePrint reads the code, without running it, and draws the map.

![The welcome screen: paste a repository link or choose a folder](web/screens/welcome.png)

Just want to look around? Open `web/index.html` in a desktop browser. Four projects are already mapped, with nothing to
install: Flaskr (the blog app from Flask's tutorial), Flask, Express and Gin.

## 2. Explore the map

This is the first screen you see, called **Universe**. Every folder is a circle, its files and functions are circles
inside it, and the lines show what uses what. This is all of Flask: 236 files.

![The whole Flask project as one map: folders as circles inside circles, with lines to the packages it relies on](web/screens/universe-whole.png)

### Point at anything to see what it is

Its connections light up, and a short note says what it is for, in its authors' words where they wrote some.

![Pointing at a file: its connections light up and a note says what it does](web/screens/universe-folder.png)

### Click to fly inside

A large file opens into every function it holds, with what uses it on the left and what it uses on the right.

![Inside app.py: the Flask class with all of its functions](web/screens/universe-file.png)

### Follow the connections

One file of a small blog app, and every page, table and package it touches.

![Inside blog.py: its functions, joined to pages, tables and other files](web/screens/universe-links.png)

### Go all the way down to one function

What it takes, gives back and changes, in plain words. Keep going and you read the real code, with a plain sentence
above most lines: "If `username` is empty or not set", "Saves the changes in the database".

![Inside the login function: its lines, what they use, and what it takes and gives back](web/screens/universe.png)

## 3. See it in layers

The **Blueprint** view stacks the app's files in layers, with the connections between them. An app with screens and data
gets screens, server and data. A library, like this one, gets front, middle and foundations.

![Flask as three stacked layers, with the number of links between them](web/screens/blueprint.png)

**Open a layer** and every file is there, grouped by folder, with each function and what it does. You can also pick an
action and follow it, step by step, from the screen that calls it to the data it works with.

![An open layer: cards for each file, listing its functions](web/screens/layer.png)

## 4. See what people can do

**Features** turns a web app into cards, such as create an account, sign in or delete a post. Open one to read its story
in the app's own words: what you choose, what you fill in, what gets saved and what can stop you. Then play it through
step by step, with the line of code behind each step, or print the whole app on one page.

![The story of "Create a post" in an example blog, then the same thing step by step](web/screens/story.png)

The stories are at their best in Flask and Django apps that make their own pages. Express apps have them too, though
they say less, above all when the app has no pages of its own.

For Flask apps, **Learn this app** also walks through how it starts, how a page reaches the browser, what happens when a
form is sent, where data is saved and how login protects a page.

## What it works with

| Your app | The map and plain words | Feature cards |
|---|---|---|
| Flask | Yes, at its best, with the popular add-ons | Yes, with stories, plus **Learn this app** |
| Django | Yes | Yes, with stories |
| Express | Yes | Yes, with shorter stories |
| FastAPI | Yes | Yes, without stories |
| Runs only in the browser (a game, a site) | Yes | The buttons on its pages |
| Other Python | Yes | Only buttons written into its pages |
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
| `blueprint/stories.py` | Reads the page titles, fields, buttons and messages that tell each feature's story, and the routes of Django and Express |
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
