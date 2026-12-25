"""What common names mean by convention, in plain words. One entry per line: a name, or several, then its meaning."""

from __future__ import annotations

import re


def _table(text: str) -> dict[str, str]:
    rows = (line.partition(": ") for line in text.strip().splitlines())
    return {name: meaning for names, _, meaning in rows for name in names.split()}


# The folders of a game made with Unity.
UNITY = _table("""
Assets: Everything the game is made of: its scripts, pictures, sounds and levels.
ProjectSettings: The settings of the whole game, written by Unity.
Packages: The extra parts of Unity that the game uses.
Scenes: The levels and screens of the game.
Scripts: The code of the game.
Sprites: The pictures of the characters and things in the game.
Materials: How surfaces look: their colour, shine and texture.
Prefabs: Ready-made things that can be placed in the game again and again.
Settings: Settings for how the game is drawn.
""")

FOLDERS = _table("""
src source: The main source code, the part that does the project's work.
lib: The library code that does the project's work.
app: The application itself.
cmd: The programs you can run, one per folder.
bin: Programs and scripts you run from the terminal.
internal: Code meant only for this project, not for others to use.
pkg packages: Separate packages that make up the project.
test tests spec specs __tests__: Automatic checks that the code still does what it should.
e2e: Checks that use the whole app the way a person would.
fixtures testdata: Sample files that the checks work on.
mocks __mocks__: Stand-ins that checks use in place of the real thing.
adr adrs decisions: Decisions about how the project is built, each with its reasons.
tickets: Pieces of work, each described on its own page.
.claude: Instructions and settings for Claude Code, an AI assistant that helps write the project.
docs doc documentation: The documentation, written for people who use or build the project.
example examples samples demo demos: Small working examples of how to use the project.
script scripts tools: Helper programs for the people who work on the project.
bench benchmark benchmarks: Programs that measure how fast the code is.
static public assets: Files sent to the browser as they are, such as images and styles.
images img icons: Pictures the project uses.
styles css: How the pages look: colours, sizes and layout.
templates views layouts: Page templates that are filled with data and shown to the user.
components: Reusable pieces of the user interface.
pages screens: The pages or screens a user can open.
hooks: Reusable pieces of behaviour for the user interface.
store stores state: Where the app keeps its shared data while it runs.
context contexts: Data shared between many parts of the user interface.
routes routers: Which code answers which web address.
controllers handlers: Code that receives requests and decides what to answer.
middleware middlewares: Steps every request passes through before or after it is answered.
services: Code that does one job for the rest of the app, such as talking to a database or another system.
api: The addresses other programs use to talk to this one.
models entities: The kinds of data the app works with.
schemas: The shape that data must have to be accepted.
db database: Everything about storing data in the database.
migrations: Step-by-step changes to the database, applied in order.
types typings: Descriptions of the shape of the data, used to catch mistakes.
utils util helpers common shared: Small helpers used in many places.
config configs settings: The project's settings.
locales locale i18n translations: The texts of the app in different languages.
plugins extensions: Optional additions that plug into the project.
vendor third_party node_modules bower_components: Code written by others and copied in. BluePrint doesn't open it.
dist target .next: Built automatically from the source. BluePrint doesn't open it.
.github: Settings for GitHub, where the project is hosted.
workflows: Jobs GitHub runs automatically, such as checking every change.
ISSUE_TEMPLATE: Forms people fill in when they report a problem.
.devcontainer: A ready-made workspace, so everyone develops with the same setup.
.vscode: Settings for the VS Code editor.
.husky: Checks that run automatically before a change is saved to git.
""")

FILES = _table("""
readme: The introduction: what the project is and how to start.
license licence copying: The legal terms for using this code.
changelog changes history: What changed in each version.
contributing: How to help with the project.
code_of_conduct: How people are expected to treat each other in this project.
security: How to report a security problem.
codeowners: Who must approve changes to which files.
authors contributors: Who made the project.
notice: Legal credits for code that came from others.
pyproject.toml: The project's name and version, the packages it needs and the settings of its tools.
conftest.py: Prepares what the checks share. The checking tool, pytest, loads it by itself.
setup.py setup.cfg: How to install the project, and which packages it needs.
manifest.in: Which extra files to include when the project is published.
requirements.txt: The Python packages the project needs.
requirements-dev.txt dev-requirements.txt: The Python packages needed to work on the project.
tox.ini noxfile.py: How to run the checks on several Python versions.
pytest.ini .coveragerc: Settings for the tool that runs the checks.
uv.lock poetry.lock pipfile.lock pdm.lock: The exact version of every package, so each computer installs the same. Written by a tool.
package-lock.json yarn.lock pnpm-lock.yaml bun.lockb npm-shrinkwrap.json: The exact version of every package, so each computer installs the same. Written by a tool.
package.json: The project's name and version, the packages it needs and the commands to run it.
tsconfig.json jsconfig.json: Settings for TypeScript, which checks the code for mistakes.
go.mod: The project's name and the Go packages it needs.
go.sum: Fingerprints of those packages, to make sure nobody changed them. Written by a tool.
cargo.toml: The project's name and version and the Rust packages it needs.
cargo.lock gemfile.lock composer.lock: The exact version of every package, so each computer installs the same. Written by a tool.
gemfile: The Ruby packages the project needs.
composer.json: The project's name and the PHP packages it needs.
pom.xml build.gradle build.gradle.kts settings.gradle: How to build the project, and which packages it needs.
podfile: The iOS packages the project needs.
makefile justfile rakefile: Shortcuts for common tasks, run from the terminal.
dockerfile: The recipe for packing the project into a container, so it runs the same everywhere.
docker-compose.yml docker-compose.yaml compose.yml compose.yaml: Which services to start together, and how they connect.
.dockerignore: What to leave out of the container.
procfile: Which programs the hosting service should start.
vercel.json netlify.toml fly.toml render.yaml: Settings for the service that puts the project online.
.gitignore: Files git should leave out, such as temporary ones.
.gitattributes: How git should treat certain files.
.gitmodules: Other projects that are included inside this one.
.git-blame-ignore-revs: Changes that only moved or tidied code, so history searches can skip them.
.editorconfig: Shared settings for text editors, such as how wide an indent is.
.pre-commit-config.yaml: Checks that run automatically before a change is saved to git.
.eslintrc .eslintrc.js .eslintrc.json .eslintrc.yml .eslintignore eslint.config.js eslint.config.mjs: Settings for ESLint, which spots mistakes in JavaScript.
.prettierrc .prettierignore prettier.config.js: Settings for Prettier, which tidies the look of the code.
.golangci.yml .golangci.yaml: Settings for the tool that spots mistakes in Go code.
.goreleaser.yaml .goreleaser.yml: How new versions are built and published.
.readthedocs.yaml .readthedocs.yml: How the documentation website is built.
.npmrc: Settings for npm, which installs packages.
.npmignore: What to leave out when the package is published.
.nvmrc .node-version .python-version .ruby-version .tool-versions: Which version of the language to use.
.env.example .env.sample .env.template: A list of the private settings the project needs, without the real values.
.borp.yaml .taprc .mocharc.yml .nycrc jest.config.js jest.config.ts vitest.config.ts: Settings for the tool that runs the checks.
vite.config.js vite.config.ts webpack.config.js rollup.config.js next.config.js next.config.mjs: How the code is packed for the browser.
tailwind.config.js tailwind.config.ts postcss.config.js: Settings for the tool that builds the styles.
dependabot.yml renovate.json: Asks for automatic updates of the packages the project uses.
codecov.yml .codecov.yml: Settings for the service that measures how much code the checks cover.
funding.yml: Where people can support the project with money.
stale.yml labeler.yml lock.yml: Keeps the project's list of reported problems tidy.
pull_request_template.md: What to write when proposing a change.
issue_template.md: What to write when reporting a problem.
robots.txt: Tells search engines which pages to skip.
index.html: The first page a browser opens.
py.typed: An empty marker that says this package describes its types.
""")

ENDINGS = _table("""
.md .rst .txt .adoc .mdx: A page of text for people to read.
.html .htm .jinja .jinja2 .j2 .ejs .hbs .pug .tmpl .erb .mustache .phtml: A page template.
.css .scss .sass .less: How pages look: colours, sizes and layout.
.json .yaml .yml .toml .ini .cfg .conf .xml: Settings or data.
.csv .tsv .parquet: A table of data.
.sql: Commands for the database.
.sh .bash .zsh .bat .ps1: Commands to run in the terminal.
.png .jpg .jpeg .gif .svg .ico .webp .avif: A picture.
.woff .woff2 .ttf .otf .eot: A font, the shape of the letters.
.mp3 .wav .ogg .mp4 .webm .mov: Sound or video.
.pdf: A document.
.zip .gz .tar .tgz: Files packed into one.
.proto .graphql .gql: The shape of the messages that programs send each other.
.ipynb: A notebook that mixes text, code and results.
.lock: Exact versions of packages. Written by a tool.
.pyi: Describes the types in a Python file, without the code that runs.
.patch .diff: A change to be applied to other files.
""")

LANGUAGES = _table("""
py: Python
js jsx mjs cjs: JavaScript
ts tsx: TypeScript
vue: Vue
svelte: Svelte
go: Go
rs: Rust
java: Java
kt: Kotlin
swift: Swift
c: C
h cc cpp hpp: C or C++
m: Objective-C
cs: C#
rb: Ruby
php: PHP
scala: Scala
dart: Dart
lua: Lua
ex exs: Elixir
""")

# Outside packages and services. Written for someone who has never heard of them.
OUTSIDE = _table("""
psycopg psycopg2 asyncpg pg postgres github.com/lib/pq github.com/jackc/pgx: Talks to a PostgreSQL database.
mysql mysql2 pymysql MySQLdb: Talks to a MySQL database.
better-sqlite3 sqlite3 aiosqlite: Stores data in one file, using SQLite.
mongodb mongoose pymongo motor go.mongodb.org/mongo-driver/v2: Talks to a MongoDB database.
redis ioredis: Talks to Redis, a very fast store for short-lived data.
sqlalchemy sqlmodel peewee tortoise prisma @prisma/client typeorm sequelize knex drizzle-orm gorm.io/gorm: Reads and writes the database without hand-written SQL.
alembic flask_migrate: Changes the structure of the database step by step.
flask_sqlalchemy sqlalchemy.orm: Reads and writes the database without hand-written SQL.
flask_login: Keeps track of who is logged in.
flask_wtf: Shows forms, checks them, and refuses forms sent from other websites.
wtforms: Describes forms and checks what people fill in.
wtforms.validators: Checks what people fill in.
email_validator: Checks whether an email address can exist.
flask_mail: Sends emails.
flask_bcrypt: Scrambles passwords, so that they can be kept safely.
flask_moment: Shows dates and times the way each visitor is used to.
flask_babel: Shows the app in several languages.
flask_limiter: Stops visitors who ask for too much too fast.
flask_caching: Remembers finished answers, so that they don't have to be made again.
flask_cors: Lets other websites talk to this app.
flask_restful flask_restx: Builds web addresses that answer with data instead of pages.
flask_admin: Adds pages for looking at the database and changing it.
flask_socketio: Lets the app and the page talk to each other all the time.
flask_jwt_extended: Checks visitors by a signed ticket that they send along.
flask_marshmallow: Turns objects into plain data and back.
elasticsearch @elastic/elasticsearch: Talks to Elasticsearch, which searches large amounts of text.
celery bull bullmq rq dramatiq: Runs slow jobs in the background.
kafkajs kafka confluent_kafka pika amqplib: Sends messages between programs.
boto3 botocore aws-sdk @aws-sdk/client-s3: Talks to Amazon's cloud services.
firebase firebase-admin firebase_admin: Talks to Firebase, Google's service for app data and sign-in.
supabase @supabase/supabase-js: Talks to Supabase, a service with a database and sign-in.
stripe: Takes payments through Stripe.
twilio: Sends text messages and calls through Twilio.
sendgrid @sendgrid/mail nodemailer resend: Sends email.
openai anthropic @anthropic-ai/sdk langchain: Talks to an AI model.
sentry_sdk @sentry/node @sentry/react: Reports crashes to Sentry.
flask express fastify koa hono fastapi starlette bottle github.com/gin-gonic/gin: A web framework: it receives requests and sends answers.
django rest_framework: A full web framework with database, pages and admin.
werkzeug: The toolbox under Flask: it reads web requests and builds answers.
jinja2 ejs hbs handlebars pug mustache nunjucks: Fills page templates with data.
markupsafe: Makes text safe to place inside a web page.
itsdangerous: Signs data so nobody can change it unnoticed.
click argparse commander yargs typer github.com/spf13/cobra: Builds commands for the terminal.
dotenv python-dotenv: Reads private settings from a `.env` file.
blinker: Lets one part announce that something happened, so others can react.
cryptography bcrypt argon2 pbkdf2-password: Protects secrets with encryption.
jsonwebtoken jwt jose github.com/golang-jwt/jwt: Makes and checks sign-in tokens.
passport next-auth authlib: Handles signing in.
requests httpx aiohttp axios got node-fetch undici urllib3 superagent: Sends requests to other websites and services.
certifi trustme: Certificates, used for secure connections.
charset_normalizer chardet iconv-lite: Works out which alphabet and encoding a text uses.
idna: Handles web addresses with letters outside English.
pytest unittest2 mocha jest vitest tap ava borp github.com/stretchr/testify: Runs the automatic checks.
chai should sinon proxyquire: Helps write the automatic checks.
supertest light-my-request @fastify/pre-commit: Sends pretend requests to the app, for the checks.
tstyche tsd: Checks that the type descriptions are right.
numpy: Fast maths on large sets of numbers.
pandas polars: Works with tables of data.
matplotlib plotly seaborn d3 chart.js recharts: Draws charts.
sklearn scikit-learn xgboost: Learns patterns from data.
torch tensorflow keras: Trains and runs neural networks.
PIL pillow sharp: Reads and changes pictures.
bs4 beautifulsoup4 lxml cheerio: Reads the content of web pages.
yaml pyyaml js-yaml yamljs github.com/goccy/go-yaml: Reads YAML, a format for settings.
github.com/pelletier/go-toml: Reads TOML, a format for settings.
pydantic marshmallow zod joi yup ajv @fastify/ajv-compiler github.com/go-playground/validator: Checks that data has the right shape.
fast-json-stringify github.com/json-iterator/go github.com/goccy/go-json github.com/bytedance/sonic: Writes JSON, faster than the built-in way.
github.com/ugorji/go: Packs data into a small, fast format.
google.golang.org/protobuf/proto google.golang.org/protobuf: Packs data into Google's compact message format.
react preact vue svelte solid-js @angular/core: Builds the user interface from components.
react-dom: Puts React's interface on the web page.
next nuxt: A framework for websites built from components.
react-router react-router-dom vue-router: Decides which page to show for each address.
redux zustand mobx pinia @reduxjs/toolkit: Keeps the app's shared data in one place.
tailwindcss styled-components: Styles the pages.
jquery: Helps change web pages from JavaScript.
three: Draws 3D scenes in the browser.
socket.io socket.io-client ws websockets: Keeps a live connection open, for instant messages.
lodash underscore ramda: A box of small everyday helpers.
moment dayjs date-fns luxon: Works with dates and times.
uuid nanoid: Makes unique ids.
debug pino winston morgan loguru structlog log4js: Writes down what the program is doing.
body-parser cookie-parser cookie-session express-session cookies cors helmet multer method-override: Adds one ability to a web server, such as reading cookies.
typing_extensions _typeshed: Newer Python type features. They only help catch mistakes.
setuptools: Packs and installs Python projects.
sphinx pallets_sphinx_themes: Turns the documentation into a website.
eslint neostandard prettier: Spots mistakes and tidies the code.
github.com/quic-go/quic-go: Speaks HTTP/3, the newest and fastest version of the web's language.
github.com/gin-contrib/sse: Sends a live stream of events to the browser.
github.com/mattn/go-isatty: Tells whether the program is running in a terminal.
golang.org/x/net: Extra networking tools from the makers of Go.
github.com/modern-go/reflect2 merge-descriptors delegates: Low-level helper for inspecting and copying objects.
packaging: Reads and compares version numbers.
docutils: Turns plain text pages into web pages.
asgiref: Connects ordinary Python code with code that does many things at once.
escape-html: Makes text safe to place inside a web page.
http-errors http-assert statuses: Makes web errors, such as “404 Not Found”.
finalhandler: Gives the last answer when nothing else did, such as “not found”.
router find-my-way path-to-regexp @koa/router: Finds which code should answer a web address.
serve-static send koa-send koa-static: Sends files to the browser.
accepts type-is content-type mime-types vary negotiator: Works out which kind of content the browser wants or sent.
fresh etag: Tells whether the browser already has the newest copy.
range-parser content-disposition parseurl encodeurl qs proxy-addr content-length: Reads or writes one piece of a web request.
cookie cookie-signature: Reads, writes and signs cookies.
on-finished destroy ee-first: Notices when a request or file is finished.
once after koa-compose reusify steed: Controls when functions run, and in which order.
depd process-warning: Warns when old features are used.
marked markdown-it remark: Turns Markdown text into web pages.
vhost: Serves several websites from one server.
connect-redis: Keeps sign-in sessions in Redis.
UIKit AppKit SwiftUI: Apple's toolkit for building the user interface.
serde: Turns data into text and back.
tokio: Lets many tasks run at the same time.
image:postgres: A PostgreSQL database.
image:mysql image:mariadb: A MySQL-style database.
image:mongo: A MongoDB database.
image:redis image:valkey: Redis, a very fast store for short-lived data.
image:nginx image:traefik image:caddy: The front door: it receives web traffic and passes it on.
image:rabbitmq image:kafka: Passes messages between programs.
image:elasticsearch image:opensearch: Searches large amounts of text.
image:minio: Stores files, like Amazon's S3.
image:grafana: Shows charts of how the system is doing.
image:prometheus: Collects measurements of how the system is doing.
""")

# Words that show up in explanations and that a learner may not know yet.
WORDS = _table("""
API: The list of things one program lets other programs ask of it.
HTTP: The language browsers and web servers use to talk to each other.
WSGI: The agreed way for Python web apps and web servers to talk to each other.
ASGI: Like WSGI, but able to handle many slow requests at the same time.
JSON: A simple text format for sending data between programs.
XML: An older text format for data, written with tags like web pages.
YAML: A text format for settings that is easy for people to read.
TOML: A text format for settings, written as `name = value`.
URL: A web address.
CLI: A program you use by typing commands in a terminal.
I/O IO: Reading from or writing to something outside the program, such as a file or the network.
request: A message from a browser or another program, asking the server for something.
response: What the server sends back.
header headers: Extra facts sent along with a web message, such as what kind of content it holds.
cookie cookies: A small note the browser keeps and sends back with every request.
session sessions: What the app remembers about one visitor between requests.
middleware: A step every request passes through before or after it is answered.
route routes router: The rule that decides which code answers which web address.
endpoint: One address where the app can be asked for something.
blueprint: In Flask, a group of pages and features that can be plugged into an app.
template templates: A page with gaps that get filled with data.
render renders rendered: To turn data and a template into the final page or text.
context: The facts that belong to the job being done right now, such as the current request.
callback callbacks: A function you hand over so it can be run later.
handler handlers: Code that runs when a certain thing happens.
hook hooks: A place where you can add your own code to an existing process.
decorator decorate: In Python, a line starting with `@` that adds behaviour to the function below it.
class subclass subclasses: A plan for making objects. A subclass starts from another class and changes parts of it.
instance: One object made from a class.
interface: A promise about which functions something has, without saying how they work.
constructor: The function that sets up a new object.
prototype: In JavaScript, the object that others copy their abilities from.
async asynchronous: Can wait for something slow without stopping everything else.
thread threads: One of several lines of work a program does at the same time.
module modules: One file of code that others can import.
package: A bundle of code that can be installed and reused.
import imports: To bring code from another file or package into this one.
parameter parameters argument arguments: Something you give a function so it can do its work.
exception exceptions: An error the program can catch and deal with.
regex: A pattern for finding text.
cache cached: To keep a result, so it doesn't have to be worked out again.
serialize serialization marshal marshals: To turn data into text or bytes, so it can be stored or sent.
encoding: The rule for turning letters into bytes.
MIME: The label that says what kind of content something is, such as `text/html`.
proxy: Something that stands in for another thing and passes messages on.
token: A piece of text that proves who you are, or one word a program reads.
validate validation: To check that data is correct before using it.
query: A question to a database, or the part of a web address after `?`.
pointer: A value that says where something is stored.
struct: A group of named values kept together.
stream streaming: To send or read something bit by bit instead of all at once.
debug debugger: To look for mistakes while the program runs.
deploy deployment: To put a program online so people can use it.
dependency dependencies: Code from others that the project needs.
namespace: A separate space for names, so equal names don't clash.
mutable: Can be changed after it was made.
signal signals: A message that something happened. Other code can listen for it.
Jinja: The tool Flask uses to fill page templates with data.
Werkzeug: The toolbox under Flask that reads requests and builds responses.
binding: In Gin, copying the data of a request into the program's own values.
etag ETag: A fingerprint of a page, so the browser knows whether its copy is still good.
buffer: A piece of memory that holds data while it is being moved.
framework: Ready-made code that gives an app its basic structure.
IP: The number that identifies a computer on a network.
TLS SSL: The encryption behind addresses that start with `https`.
""")

# One of them, then several.
TYPES = {name: tuple(meaning.split(" | ")) for name, meaning in _table("""
str string String CharSequence Str AnyStr text: text | texts
char Character rune: a letter | letters
int Int integer Integer long Long short int8 int16 int32 int64 uint uint8 uint16 uint32 uint64 i8 i16 i32 i64 u8 u16 u32 u64 usize isize size_t: a whole number | whole numbers
float Float double Double number Number decimal Decimal complex float32 float64 f32 f64: a number | numbers
bool Bool boolean Boolean TypeIs TypeGuard: true or false | true-or-false values
bytes bytearray Buffer: raw data | pieces of raw data
None nil null undefined void Void NoneType Unit never: nothing | nothing
Any any unknown mixed AnyObject interface{} *: anything | values of any kind
object Object: an object | objects
Callable callable Function function func Func Closure: a function | functions
dict Dict Mapping MutableMapping map Map HashMap Hash Record Dictionary BTreeMap: named values | groups of named values
tuple Tuple: a group of values | groups of values
list List Sequence MutableSequence Collection Iterable Array array Vec Slice ArrayList IEnumerable: a list | lists
set Set frozenset AbstractSet HashSet: a list without repeats | lists without repeats
Iterator Generator AsyncIterator AsyncGenerator AsyncIterable: values, one at a time | series of values
Exception BaseException Error error Throwable: an error | errors
Path PathLike: the place of a file (`{name}`) | places of files
datetime DateTime: a date and time | dates and times
date Date: a date | dates
timedelta Duration: a length of time (`{name}`) | lengths of time
""").items()}

# Tests of Flask-Login and Flask-WTF, and what it means when they fail.
MEANS = _table("""
current_user.is_authenticated: the visitor is logged in | the visitor is not logged in
current_user.is_anonymous: the visitor is not logged in | the visitor is logged in
.has_next: there is a next page | there is no next page
.has_prev: there is a page before this one | there is no page before this one
.validate_on_submit(): the form was sent and filled in correctly | the form was not sent, or not filled in correctly
""")

# Names that nearly every project uses in the same way. Only a hint, for when nothing better is known.
USUALLY = _table("""
req request: the request that came in
res response: the answer that will be sent back
next: a function that passes the work on to the next step
cb callback done: a function to run when the work is done
fn func: a function
err error: what went wrong, if anything did
opts options: extra choices
""")

# What reaches beyond the program itself.
TOUCHES = [(re.compile(pattern), words) for pattern, words in (
    (r"(?<![\w.$])(?:print|puts|printf|println!?|echo)\(|\b(?:console\.(?:log|error|warn|info)|fmt\.Print\w*|System\.(?:out|err)\.\w+|click\.s?echo|Console\.Write\w*|(?:sys|process)\.std(?:out|err)\.write)\(", "Writes on the screen."),
    (r"(?<![\w.$])input\(", "Asks the person at the keyboard."),
    (r"(?<![\w.$])open\(|\b(?:fs|os|File)\.(?:open|Open|OpenFile)\w*\(", "Opens a file."),
    (r"\.read_(?:text|bytes)\(|\bfs(?:\.promises)?\.(?:readFile|createReadStream)\w*\(|\bos\.ReadFile\(|\bFile\.read\w*\(", "Reads a file."),
    (r"\.write_(?:text|bytes)\(|\bfs(?:\.promises)?\.(?:writeFile|appendFile|createWriteStream)\w*\(|\bos\.(?:Create|WriteFile)\(|\bFile\.write\w*\(", "Writes a file."),
    (r"\bos\.(?:remove|unlink|rmdir|Remove|RemoveAll)\(|\bshutil\.rmtree\(|\bfs(?:\.promises)?\.(?:unlink|rm|rmdir)\w*\(", "Deletes files."),
    (r"\bos\.(?:environ\b|getenv\(|Getenv\(|LookupEnv\()|\bprocess\.env\b|\bSystem\.getenv\(", "Reads settings of the computer it runs on (environment variables)."),
    (r"\bdb\.session\.(?:add|add_all|merge)\(", "Adds to the database."),
    (r"\bdb\.session\.delete\(", "Deletes from the database."),
    (r"\bdb\.session\.commit\(", "Saves its changes in the database."),
    (r"\btime\.[sS]leep\(|\basyncio\.sleep\(|\bThread\.sleep\(", "Waits for a while."),
    (r"(?<![\w$])setTimeout\(", "Runs something a little later."),
    (r"\bsubprocess\.\w+\(|\bos\.system\(|\bchild_process\.\w+\(|\bexec\.Command\(", "Starts another program."),
    (r"\b(?:requests|httpx)\.(?:get|post|put|patch|delete|head|request)\(|\burlopen\(|(?<![\w.$])fetch\(|\baxios\b[.(]|\bhttp\.(?:Get|Post)\(", "Talks to another server."),
    (r"\brandom\.\w+\(|\bMath\.random\(|\bsecrets\.\w+\(|\brand\.\w+\(", "Uses chance, so the result can differ each time."),
    (r"\b(?:datetime|date)\.(?:now|utcnow|today)\(|\btime\.(?:time|monotonic|perf_counter|Now)\(|\bDate\.now\(|\bnew Date\(\s*\)", "Looks at the clock."),
    (r"\b(?:_?log(?:ger|ging)?|LOG(?:GER)?)\.(?:debug|info|warn|warning|error|exception|critical|Print\w*|Fatal\w*)\(", "Writes to the log."),
)]

# How a web page or service answers. The first quoted text says which page or address.
ANSWERS = [(re.compile(rf"\b(?:res|response|reply|ctx|c)(?:\.\w+\([^()]*\))*\.(?:{names})\("), named, plain) for names, named, plain in (
    ("render|HTML|view", "Answers with the page `{}`.", "Answers with a page."),
    ("redirect|Redirect", "Sends the visitor on to `{}`.", "Sends the visitor on to another address."),
    ("json|jsonp|JSON|IndentedJSON|PureJSON", "", "Answers with JSON."),
    ("sendFile|sendfile|download|File", "", "Answers with a file."),
    ("send|end|String", "", "Sends the answer back."),
)]

SPECIAL = _table("""
__init__ constructor: Sets up a new {owner} when one is made.
__new__: Makes a new {owner}, before it is set up.
__call__: Runs when a {owner} is called like a function.
__repr__ __str__: Describes a {owner} as text.
__enter__ __aenter__: Runs at the start of a `with` block.
__exit__ __aexit__: Runs at the end of a `with` block, even after an error.
__getattr__ __getattribute__: Decides what you get when you read a value from a {owner}.
__setattr__: Runs when a value on a {owner} is changed.
__delattr__: Runs when a value on a {owner} is removed.
__getitem__: Runs when you look something up with `[ ]`.
__setitem__: Runs when you store something with `[ ]`.
__delitem__: Runs when you remove something with `[ ]`.
__iter__ __aiter__: Lets you loop over a {owner}.
__next__ __anext__: Gives the next item in a loop.
__len__: Says how many items a {owner} holds.
__contains__: Answers whether something is `in` a {owner}.
__eq__ __ne__ __lt__ __gt__ __le__ __ge__: Compares two {owner} objects.
__hash__: Gives a number that stands for a {owner}, so it can be a dictionary key.
__bool__: Decides whether a {owner} counts as true.
__get__: Runs when this is read as a value on another object.
__set__: Runs when this is assigned as a value on another object.
__del__: Runs when a {owner} is thrown away.
__getstate__ __reduce__: Prepares a {owner} for saving.
__setstate__: Restores a {owner} that was saved.
__init_subclass__: Runs when another class builds on {owner}.
main: Where the program starts.
init: Runs once, when the program starts.
setUp setup setup_method beforeEach: Prepares things before each check.
tearDown teardown teardown_method afterEach: Cleans up after each check.
render: Draws this on the screen.
""")

VERBS = {v: v + ("es" if re.search(r"(s|x|z|ch|sh|o)$", v) else "s") for v in """
abort accept access activate add adjust allow analyze announce append apply ask assert assign attach authenticate authorize
begin bind block broadcast build bump cache calculate call cancel capture change check choose clean clear clone close collect
combine compare compile complete compute configure confirm connect consume convert count create deactivate debug decide
decode decorate decrease decrypt define delete deliver derive describe destroy detach detect determine disable discard
disconnect dispatch display divide do download draw drop dump emit enable encode encrypt end enforce ensure enter erase
escape evaluate exclude execute exit expand expect expire explain export expose extend extract fail fetch fill filter find
finalize finish fire fix flatten flush follow force format forward generate get give go grab group guess handle hash hide
highlight ignore import include increase increment indent infer inform inherit init initialize inject insert inspect install
invoke iterate join jump keep kill launch lead leave limit link list listen load locate lock log login logout look lookup
make manage map mark match measure merge migrate mock monitor mount move multiply need negotiate normalize notify observe
omit open order pack paint parse pass patch pause perform persist pick ping place play poll pop populate post preload
prepare prepend preprocess preserve press prevent print process produce prompt protect provide publish pull purge push put
query queue quit quote raise randomize read rebuild receive recompute record recover redirect reduce refresh regenerate
register reject release reload remove rename render renew repair repeat replace reply report request require reset resolve
respond restart restore resume retrieve retry return reverse revert revoke rotate round route run sanitize save scale scan
schedule scroll search seed seek select send separate serialize serve set share shift show shrink shuffle shut sign simulate
skip sleep slice sort spawn split start stop store stream strip submit subscribe subtract suggest summarize swap switch sync
synchronize tag take tell terminate throw tidy toggle track train transfer transform translate trigger trim truncate try
unbind undo unescape uninstall unlink unload unlock unmount unpack unregister unset unsubscribe unwrap update upgrade upload
use validate verify visit wait walk warn watch wrap write yield zip""".split()} | {
    "apply": "applies", "copy": "copies", "modify": "modifies", "notify": "notifies", "verify": "verifies", "retry": "retries",
    "try": "tries", "destroy": "destroys", "query": "queries", "reply": "replies", "display": "displays", "play": "plays",
    "simplify": "simplifies", "specify": "specifies", "classify": "classifies", "identify": "identifies", "tidy": "tidies",
    "multiply": "multiplies", "deny": "denies", "stringify": "stringifies", "minify": "minifies", "quit": "quits"}

# --- line by line -------------------------------------------------------------------------------
# What well-known calls give back, and what they do. `name/2` only fits with two inputs, `.name` fits after anything.
# {0} and {1} are the inputs, {of} is what stands before the dot, {text} is the first input when it is written out.

RESULTS = _table("""
len: the number of items in {0}
str String/1: {0} as text
int parseInt strconv.Atoi/1: {0} as a whole number
float Number parseFloat: {0} as a number
bool Boolean: whether {0} is set
list/0: an empty list
dict/0: an empty dictionary
set/0: an empty set
list/1 Array.from/1: {0} as a list
tuple/1: {0} as a fixed group of values
set/1 frozenset/1: {0} without repeats
dict/1: {0} as a dictionary
threading.Lock threading.RLock Lock RLock/0: a lock, which only one piece of work can hold at a time
sorted/1: {0}, put in order
sorted/2 sorted/3: {0}, put in order
reversed: {0}, from the end to the start
sum/1: the total of {0}
max/1 Math.max/1: the largest of {0}
min/1 Math.min/1: the smallest of {0}
max/2 Math.max/2: {0} or {1}, whichever is larger
min/2 Math.min/2: {0} or {1}, whichever is smaller
abs Math.abs: {0} without its minus sign
round/1 Math.round: {0}, rounded
round/2: {0}, rounded to {1} places after the point
Math.floor math.floor: {0}, rounded down
Math.ceil math.ceil: {0}, rounded up
range/1: the numbers from 0 up to {0}, without {0} itself
range/2: the numbers from {0} up to {1}, without {1} itself
type/1: the type of {0}
super/0: the class this one builds on
input: what the person at the keyboard types
open: the open file {0}
.open/0 .open/1: the open file {of}
.open_resource: the open file {text}
getattr/2: the value named {1} on {0}
getattr/3: the value named {1} on {0}, or {2} if there is none
next/1: the next item of {0}
next/2: the next item of {0}, or {1} if there is none
copy.copy copy.deepcopy structuredClone: a copy of {0}
json.loads/1 JSON.parse/1: the data written in the JSON text {0}
json.load/1: the data in the JSON file {0}
json.dumps JSON.stringify: {0}, written as JSON text
os.path.join Path pathlib.Path path.join path.resolve: the path made of {all}
os.path.dirname path.dirname: the folder that holds {0}
os.path.basename path.basename: the name at the end of the path {0}
os.path.exists os.path.isfile os.path.isdir fs.existsSync: whether {0} exists
os.path.abspath: the full path of {0}
os.environ.get/1 os.getenv/1 os.environ[] os.Getenv: the setting {text} of this computer
os.environ.get/2 os.getenv/2: the setting {text} of this computer, or {1} if there is none
os.listdir: the names of everything in the folder {0}
datetime.now datetime.datetime.now datetime.utcnow datetime.datetime.utcnow Date.now Date/0 time.time time.Now: the time right now
date.today datetime.date.today: today's date
time.monotonic time.perf_counter performance.now: the time on a stopwatch
datetime.fromisoformat: the date written in {0}
.isoformat .toISOString: {of} written as a date
.strftime: {of} written as a date, in the style {0}
.strip/0 .trim: {of} without the spaces around it
.strip/1: {of} without the {0} around it
.lower .toLowerCase strings.ToLower: {of} in small letters
.upper .toUpperCase: {of} in capital letters
.split/0: the words of {of}
.split/1 .split/2: the pieces of {of}, cut at every {0}
.splitlines: the lines of {of}
.join/1: the items of {0} as one text, with {of} in between
.replace/2: {of} with {0} changed to {1}
.format: {of}, with its open places filled in
.encode: {of} as raw data
.decode: {of} as text
.items/0: the names and values in {of}
.keys/0: the names in {of}
.values/0: the values in {of}
.copy/0 .slice/0: a copy of {of}
.get/1: {0} from {of}, or nothing if it isn't there
.get/2: {0} from {of}, or {1} if it isn't there
.pop/0: the last item, taken out of {of}
.pop/1: {0}, taken out of {of}
.pop/2: {0}, taken out of {of}, or {1} if it isn't there
.setdefault/2: {0} from {of}, set to {1} first if it isn't there
.index .indexOf: the place of {0} in {of}
.count/1: how many times {0} appears in {of}
.exists .is_file .is_dir: whether {of} exists
.read_text .read_bytes: everything in the file {of}
.read/0: everything in {of}
.readlines: the lines of {of}
.fetchone: the first row that {of} finds
.fetchall: every row that {of} finds
re.compile: the search pattern {0}
re.match re.fullmatch: the match, if {1} fits the pattern {0}
re.search: the first place in {1} that fits the pattern {0}
re.findall: everything in {1} that fits the pattern {0}
re.sub/3: {2} with everything that fits {0} changed to {1}
request.form[] request.form.get/1: the {text} typed in the form that was sent
request.form.get/2: the {text} typed in the form that was sent, or {1} if it isn't there
request.args[] request.args.get/1: {text} from the end of the web address
request.args.get: {text} from the end of the web address, or a standard value if it isn't there
request.files[] request.files.get/1: the file {text} that was sent
request.headers.get/1 request.headers[]: the {text} note that came with the request
request.get_json: the JSON data that was sent
session.get/1 session[]: {text}, as remembered about this visitor
session.get/2: {text}, as remembered about this visitor, or {1} if there is none
current_app.config[] app.config[] .config[]: the app's setting {text}
.config.get/1: the app's setting {text}, or nothing if it isn't set
.config.get/2: the app's setting {text}, or {1} if it isn't set
url_for: the web address of {text}
generate_password_hash: {0}, scrambled so that nobody can read it
check_password_hash: whether {1} is the right password
render_template render_template_string: the finished page {text}
Flask: a new Flask app
SQLAlchemy flask_sqlalchemy.SQLAlchemy: the app's link to its database
Migrate: the tool that changes the tables step by step when the classes change
LoginManager: the part that keeps track of who is logged in
Bcrypt: the tool that scrambles passwords
CSRFProtect: the guard that refuses forms sent from other websites
Mail: the part that sends emails
.generate_password_hash: {0}, scrambled so that nobody can read it
.check_password_hash: whether {1} is the right password
Blueprint: a new group of pages named {text}
.test_client: a pretend browser for {of}
.test_cli_runner: a pretend terminal for {of}
sqlite3.connect: a connection to the database {0}
.cursor: a cursor, which runs questions on {of}
secrets.token_hex secrets.token_urlsafe: a random text that nobody can guess
uuid.uuid4 crypto.randomUUID: a new random name that nothing else has
random.choice: an item of {0}, picked by chance
random.randint/2: a whole number from {0} to {1}, picked by chance
Math.random random.random: a number between 0 and 1, picked by chance
""")
RESULTS_JS = _table("""
Map/0: an empty map, which keeps values under names
Set/0: an empty set, which keeps each value only once
require: what `require` brings in from {text}
document.getElementById: the part of the page named {text}
document.querySelector .querySelector: the first part of the page that fits {0}
document.querySelectorAll .querySelectorAll: every part of the page that fits {0}
document.createElement: a new {text} for the page
document.createTextNode: a new piece of text for the page
localStorage.getItem sessionStorage.getItem: {text}, as remembered by this browser
Object.keys/1: the names in {0}
Object.values/1: the values in {0}
Object.entries/1: the names and values in {0}
Object.create/1: a new object that builds on {0}
Object.create/2: a new object that builds on {0}
Object.assign/2: {0}, with everything from {1} added
Array.isArray: whether {0} is a list
.slice/1: {of} from place {0} on
.slice/2: {of} from place {0} up to place {1}
.map: a new list, made from each item of {of}
.filter: the items of {of} that pass a test
.find: the first item of {of} that passes a test
.some: whether any item of {of} passes a test
.every: whether every item of {of} passes a test
.reduce: one value, built up from the items of {of}
.sort: {of}, put in order
.join/1: the items of {of} as one text, with {0} in between
.concat/1: {of} with {0} added at the end
.includes: whether {of} has {0}
.has/1: whether {of} has {0}
.call/1: what {of} gives back
.getAttribute .getAttribute/1: the {text} of {of}
.closest: the nearest part around {of} that fits {0}
.getBoundingClientRect: the size and place of {of} on the screen
.toFixed: {of} with {0} places after the point
.charAt/1: the letter of {of} at place {0}
.json/0: the JSON data in {of}
fetch: the answer of {0}
append/2: {0} with {1} added at the end
errors.New: a new error that says {text}
fmt.Errorf: a new error
fmt.Sprintf: a text with the values filled in
strings.Split/2: the pieces of {0}, cut at every {1}
strings.Join/2: the items of {0} as one text, with {1} in between
strings.TrimSpace: {0} without the spaces around it
strings.HasPrefix: whether {0} starts with {1}
strings.HasSuffix: whether {0} ends with {1}
strings.Contains: whether {0} has {1} in it
cap: how much room {0} has
""")

ACTIONS = _table("""
.append/1 .push/1: adds {0} to the end of {of}
.push: adds values to the end of {of}
.appendleft .unshift/1 .prepend/1: adds {0} to the start of {of}
.extend/1: adds everything in {0} to {of}
.add/1: adds {0} to {of}
.insert/2: puts {1} into {of}, at place {0}
.update/1: adds {0} to {of}, over what has the same name
.setdefault/2: sets {0} in {of} to {1}, unless it is already there
.pop/0: takes the last item out of {of}
.pop/1 .pop/2 .remove/1 .discard/1 .delete/1: takes {0} out of {of}
.clear: empties {of}
.sort: puts {of} in order
.reverse: turns the order of {of} around
.set/2: sets {0} in {of} to {1}
print/1 click.echo/1 console.log/1 fmt.Println/1: shows {0} on the screen
print click.echo console.log fmt.Println fmt.Printf fmt.Print: shows a text on the screen
console.error console.warn: shows a problem in the browser's or terminal's log
flash: keeps a message to show the visitor on the next page: {0}
session.clear: forgets everything remembered about this visitor
abort/1: stops here and answers with error {0}
abort/2: stops here and answers with error {0} and the words {1}
.session.add/1 session.add/1: gets {0} ready to be saved in the database
.session.add_all/1 session.add_all/1: gets everything in {0} ready to be saved in the database
db.session.delete/1: gets {0} ready to be deleted from the database
.session.flush session.flush: sends the changes to the database, where they can still be undone
.session.refresh/1 session.refresh/1: reads {0} from the database again
.create_all: makes the tables that aren't in the database yet
.drop_all: deletes every table in the database
login_user/1 flask_login.login_user/1: logs {0} in
login_user/2 flask_login.login_user/2: logs {0} in; {1} decides whether they stay logged in after closing the browser
logout_user flask_login.logout_user: logs the visitor out
.populate_obj/1: copies what was filled in on {of} to {0}
mail.send/1: sends the email {0}
.commit: saves the changes in the database
.rollback: undoes the changes that were not saved yet
.executescript: runs all the SQL in {0}
.execute .executemany: runs {0} on the database
.close: closes {of}
.write/1: writes {0} to {of}
.write_text/1 .write_bytes/1: writes {0} to the file {of}
.flush: makes sure that everything written to {of} has really been saved
.mkdir: makes the folder {of}
.unlink/0: deletes the file {of}
os.makedirs os.mkdir: makes the folder {0}
os.remove os.unlink fs.unlinkSync: deletes the file {0}
shutil.rmtree: deletes the folder {0} and everything in it
time.sleep asyncio.sleep: waits for {0} seconds
sys.exit: ends the program
setattr/3: sets the value named {1} on {0} to {2}
.register_blueprint: adds the pages of {0} to {of}
.add_url_rule: adds the web address {0} to {of}
.teardown_appcontext/1: asks {of} to run {0} when a visit is over, to clean up
.cli.add_command: adds {0} to the app's commands for the terminal
.config.from_mapping: sets the app's settings
.config.from_pyfile .config.from_object .config.from_prefixed_env: reads the app's settings from {0}
.config.update: changes the app's settings
.init_app/1: connects {of} to {0}
.init_app/2: connects {of} to {0} and {1}
.raise_for_status: stops with an error if {of} was a failure
.start/0: starts {of}
.run/0: starts {of}
super().__init__: runs the setup of the class this one builds on
super: runs the setup of the class this one builds on
.preventDefault: stops the browser from doing what it normally does here
.stopPropagation: stops this event from reaching the parts around it
.appendChild/1 .append/1 .append/2 .append/3 .append/4: adds {all} to the end of {of}
.appendChild .append: adds something to the end of {of}
.removeChild/1: takes {0} out of {of}
.remove/0: takes {of} off the page
.replaceChildren/0: empties {of}
.replaceChildren: replaces everything inside {of}
.classList.add: gives {of} the style {0}
.classList.remove: takes the style {0} away from {of}
.classList.toggle: switches the style {0} of {of} on or off
.setAttribute/2: sets the {text} of {of} to {1}
.removeAttribute: takes the {text} away from {of}
.scrollIntoView: scrolls until {of} can be seen
.dispatchEvent/1: tells {of} that something happened: {0}
.focus/0: puts the cursor in {of}
localStorage.setItem sessionStorage.setItem: asks this browser to remember {1} as {text}
localStorage.removeItem: asks this browser to forget {text}
clearTimeout clearInterval: cancels the wait {0}
.next .Next: passes the work on to the next step
next/0: passes the work on to the next step
next/1: passes {0} on to the next step
log.Println log.Printf log.Print: writes a note to the log
t.Error t.Errorf t.Fatal t.Fatalf: makes this check fail, with a message
assert.Equal/3 require.Equal/3: makes sure that {2} is {1}
assert.strictEqual/2 assert.equal/2 assert.deepEqual/2: makes sure that {0} is {1}
assert.Contains/3: makes sure that {1} has {2} in it
assert.True/2 require.True/2: makes sure that {1} is true
assert.False/2: makes sure that {1} is false
assert.NoError/2 require.NoError/2: makes sure that nothing went wrong
assert.Error/2 require.Error/2: makes sure that something went wrong
assert.Nil/2: makes sure that {1} is nothing
assert.NotNil/2: makes sure that {1} has a value
assert.Empty/2: makes sure that {1} is empty
assert.Len/3: makes sure that {1} has {2} items
.Lock: makes other work wait until {of} is free again
.Unlock: lets other work use {of} again
panic: stops the program with an error: {0}
""")

# What stands above a function or a class and changes how it is used.
DECORATORS = _table("""
property cached_property functools.cached_property: Lets the function below be read like a plain value, without brackets.
staticmethod: The function below belongs to the class, but doesn't need an object.
classmethod: The function below works on the class itself, not on one object.
abstractmethod abc.abstractmethod: Every class that builds on this one has to fill in the function below.
dataclass dataclasses.dataclass: Python writes the setup of the class below, from the values listed in it.
functools.wraps wraps: Gives the function below the name and the notes of {0}.
contextmanager contextlib.contextmanager: Lets the function below be used with the word `with`.
pytest.fixture fixture pytest_asyncio.fixture: Prepares something that the checks can ask for by name.
pytest.mark.parametrize: Runs the check below once for each value of {text}.
pytest.mark.skip pytest.mark.skipif: Leaves out the check below in some cases.
functools.lru_cache functools.cache lru_cache cache: Remembers the answers of the function below, so nothing is worked out twice.
.before_request .before_app_request: Runs the function below before every visit to a page.
.after_request .after_app_request: Runs the function below after every visit to a page.
.teardown_appcontext .teardown_request: Runs the function below when a visit is over, to clean up.
.context_processor .app_context_processor: Hands what the function below gives back to every page.
.errorhandler .app_errorhandler: Runs the function below when error {0} happens.
.template_filter .app_template_filter: Lets pages use the function below to change how a value looks.
.command/0 command/0: Makes the function below a command for the terminal.
.command .cli.command: Makes the function below a command for the terminal: {text}.
click.option click.argument .option .argument: Adds {text} to the command, for people to fill in.
overload t.overload typing.overload: Describes one way to call the function below, for tools that check types.
.setter: Runs the function below when someone changes this value.
flask_login.login_required: Only visitors who are logged in reach the function below. The others have to log in first.
.user_loader: On every visit, Flask-Login asks the function below who is logged in.
login_required .login_required: Meant to let only visitors who are logged in reach the function below.
""")

# The numbers a web app answers with.
CODES = _table("""
200: all is well
201: something new was made
204: done, with nothing to show
301 302 303: look somewhere else
400: the request makes no sense
401: log in first
403: not allowed
404: not found
405: not asked in the right way
409: it clashes with something
422: the data isn't right
429: too many requests
500: something broke in the app
""")

# What people bring in from Python itself and from Flask.
NAMED = _table("""
os: Works with the files, folders and settings of the computer.
os.path: Works with the places of files.
sys: Works with Python itself, such as how the program was started.
re: Finds patterns in text.
json: Reads and writes JSON, a simple text format for data.
csv: Reads and writes tables kept as text.
time: Looks at the clock and waits.
datetime datetime.datetime: Works with dates and times.
datetime.timedelta: Lengths of time, such as three days.
datetime.date: Works with dates.
math: Does harder sums, such as roots and rounding.
random: Picks things by chance.
secrets: Makes random texts that nobody can guess.
hashlib: Turns data into a short fingerprint.
functools: Tools that work on other functions.
functools.wraps: Lets a new function keep the name and notes of the one it stands in for.
functools.partial: Makes a new function with some of the inputs already filled in.
itertools: Tools for going through lists in clever ways.
collections: More kinds of lists and dictionaries.
collections.defaultdict: A dictionary that makes up a first value for names it doesn't know yet.
collections.Counter: Counts how often each thing appears.
pathlib pathlib.Path: Works with the places of files.
subprocess: Starts other programs.
threading: Does several things at once.
asyncio: Lets the program do other work while it waits.
logging: Writes notes about what the program is doing.
typing typing.TYPE_CHECKING: Names for kinds of values, for tools that check types.
dataclasses.dataclass: Lets Python write the setup of a class.
abc: Tools for classes that leave parts for others to fill in.
inspect: Looks inside functions and classes.
contextlib: Tools for the word `with`.
io: Treats text or data in memory like a file.
tempfile: Makes files that are only needed for a moment.
shutil: Copies, moves and deletes files and folders.
argparse: Reads the words typed after a command.
urllib.parse: Takes web addresses apart.
uuid: Makes names that nothing else has.
copy: Makes copies of values.
warnings: Shows warnings to other programmers.
unittest: Checks that code does what it should.
unittest.mock: Pretend objects that stand in for real ones in checks.
flask.Flask: The app itself: it receives each visit and picks the function that answers.
flask.Blueprint: Groups pages that belong together.
flask.flash: Keeps a message to show on the visitor's next page.
flask.g: A place to keep things during one visit.
flask.redirect: Sends the visitor on to another address.
flask.render_template: Fills in a page and gives it back.
flask.request: Everything the visitor sent, such as a form.
flask.session: What the app remembers about one visitor between visits.
flask.url_for: Finds the web address of a function.
flask.current_app: The app that is answering right now.
flask.jsonify: Turns data into a JSON answer.
flask.abort werkzeug.exceptions.abort: Stops and answers with an error page.
flask_sqlalchemy.SQLAlchemy: Reads and writes the database without hand-written SQL.
flask_migrate.Migrate: Changes the tables step by step when the classes change.
flask_login.LoginManager: Keeps track of who is logged in.
flask_login.UserMixin: Gives a class of users what Flask-Login needs to know about them.
flask_login.current_user: The visitor who is logged in, or nobody.
flask_login.login_user: Logs a visitor in.
flask_login.logout_user: Logs a visitor out.
flask_login.login_required: Keeps out visitors who are not logged in.
flask_wtf.FlaskForm: A form that fills itself in with what the visitor sent, and checks it.
werkzeug.security.generate_password_hash: Scrambles a password, so that it can be kept safely.
werkzeug.security.check_password_hash: Compares a password with its scrambled version.
""")

# What happens on a page, and what the page puts there.
EVENTS = _table("""
click: When someone clicks {}
dblclick: When someone clicks {} twice
submit: When someone sends the form {}
input: When someone types in {}
change: When someone changes {}
keydown keyup keypress: When someone presses a key on {}
focus: When the cursor goes into {}
blur: When the cursor leaves {}
mouseenter mouseover pointerenter pointerover: When the mouse goes over {}
mouseleave mouseout pointerleave pointerout: When the mouse leaves {}
mousemove pointermove: When the mouse moves over {}
mousedown pointerdown touchstart: When someone presses on {}
mouseup pointerup touchend: When someone lets go of {}
wheel scroll: When someone scrolls {}
resize: When {} changes size
load DOMContentLoaded: When {} is ready
error: When something goes wrong with {}
data: When {} hands over a piece of data
end close: When {} is done
""")
TAGS = _table("""
title: The name of the page, as the browser's tab shows it
h1: The main heading
h2 h3 h4: A smaller heading
nav: The menu
header: The top part
footer: The bottom part
main: The main part of the page
section: One part of the page
article: One piece that stands by itself, such as a post
aside: Something beside the main part
ul ol: A list
li: One item of the list
table: A table
thead: The top row of the table
tr: One row
td th: One box of the row
hr: A line across the page
p: A paragraph
head: Facts about the page that are not shown on it
body: Everything that is shown on the page
style: Starts the looks of the page
meta: A note for the browser
canvas: A place to draw on
svg: A drawing
""")

# What comes with Go itself.
PACKAGES = _table("""
bufio: reads and writes in larger pieces, which is faster
bytes: works with raw data
context: tells work that it should stop, for example when the visitor has left
crypto/subtle: compares secrets without giving anything away
encoding/base64: writes raw data as letters and numbers
encoding/json: reads and writes JSON
errors: makes errors and looks into them
fmt: puts values into text, and shows text on the screen
html/template: fills in web pages
io: reads and writes streams of data
log: writes notes about what happens
math: does calculations
net: works with network addresses and connections
net/http: receives visits and answers them, and visits other servers
net/url: reads and builds web addresses
os: works with the files and settings of the computer
path: puts addresses and paths together
path/filepath: puts file paths together
reflect: looks at the type of a value while the program runs
regexp: finds patterns in text
runtime: knows about the running program itself
sort: puts lists in order
strconv: turns text into numbers, and numbers into text
strings: works with text
sync: keeps pieces of work that run at the same time out of each other's way
sync/atomic: changes one number safely from several pieces of work
testing: runs checks
time: works with dates, times and waiting
unicode/utf8: works with letters of every language
""")
