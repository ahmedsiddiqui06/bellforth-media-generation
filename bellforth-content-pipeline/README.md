# bellforth-content-pipeline

A multi-agent pipeline that turns Bellforth's own pitch decks and public
competitor marketing content into original, on-brand social media drafts.
Three sequential agents plus a lightweight orchestrator; nothing ever
auto-publishes -- every generated post sits as `draft` until a human
approves or rejects it.

## Architecture

```
                         ┌───────────────────────┐
                         │        Pipeline        │
                         │     (orchestrator)      │
                         └───────────┬─────────────┘
                                     │ runs stages in order
                                     │ (or any stage standalone)
        ┌────────────────────────────┼────────────────────────────┐
        │                            │                             │
        ▼                            ▼                             ▼
┌───────────────────┐      ┌──────────────────┐          ┌──────────────────┐
│   Agent 1          │      │    Agent 2        │          │    Agent 3        │
│ Deck Intake        │      │ Competitor Scan   │          │ Content Generation │
│                    │      │                   │          │                   │
│ .pptx/.pdf         │      │ RSSSource         │          │ deck_insights +   │
│  -> raw_text       │      │ ManualSource      │          │ competitor_posts  │
│  -> LLM (JSON)     │      │  -> dedupe        │          │  -> LLM (JSON)    │
│ .png/.jpg/.jpeg    │      │  -> LLM (JSON)    │          │  -> generated_    │
│  -> LLM vision (JSON)│    │  -> competitor_   │          │     posts         │
│  -> deck_insights  │      │     posts         │          │     (status=draft)│
└─────────┬──────────┘      └─────────┬─────────┘          └─────────┬─────────┘
        │                             │                              │
        └─────────────────────────────┼──────────────────────────────┘
                                       ▼
                            ┌─────────────────────┐
                            │   PostgreSQL /       │
                            │   SQLite (SQLAlchemy) │
                            └─────────────────────┘
                                       ▲
                                       │ review / approve / reject
                            ┌─────────────────────┐
                            │  Human reviewer      │
                            │  (CLI: pipeline      │
                            │   review/approve/    │
                            │   reject)            │
                            └─────────────────────┘
```

Every stage wraps its work in one DB session/transaction (transaction-per-
stage): a failure partway through Agent 3, for example, never rolls back
what Agents 1 and 2 already committed. Every agent is idempotent -- re-
running `ingest-decks` skips already-processed decks, re-running
`scan-competitors` skips already-seen posts (deduped by a hash of
`source_url` + post text).

## Setup

This project uses [`uv`](https://docs.astral.sh/uv/) for dependency
management.

```bash
# install uv if you don't have it
brew install uv     # or: curl -LsSf https://astral.sh/uv/install.sh | sh

# install dependencies (creates .venv automatically)
uv sync --extra dev

# copy and fill in your environment
cp .env.example .env
# edit .env: set ANTHROPIC_API_KEY, DATABASE_URL, COMPETITOR_SOURCES, etc.
```

Don't have `uv`? A plain venv works too:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install --only-binary=:all: -e ".[dev]"
```

(`--only-binary=:all:` avoids compiling `cryptography`/`pdfminer.six` from
source on machines without a Rust/OpenSSL toolchain -- if a wheel isn't
available for your platform, install `pkg-config`/`openssl` first, or drop
the flag.)

## Database & migrations

By default `DATABASE_URL` in `.env.example` points at a local SQLite file,
so you can get running with zero infrastructure. For anything shared
(staging/production), point it at Postgres instead:

```
DATABASE_URL=postgresql+psycopg2://user:password@localhost:5432/bellforth_pipeline
```

Two ways to get the schema in place:

```bash
# Quick local/dev: create tables directly from the ORM models
uv run pipeline init-db

# Tracked migrations (preferred for shared/production DBs)
uv run alembic upgrade head

# After changing a model in src/pipeline/db/models.py, generate a new migration:
uv run alembic revision --autogenerate -m "describe the change"
uv run alembic upgrade head
```

Alembic reads its target DB URL from `pipeline.config.settings` (i.e. your
`.env`), not from `alembic.ini` -- there's a single source of truth for the
connection string.

## Running the pipeline

```bash
# Agent 1: point at a folder of .pptx/.pdf decks -- or .png/.jpg/.jpeg photos
# or screenshots of a single slide, which get routed through a vision LLM
# call instead of text extraction (omit --path to just process any decks
# already registered with processed=False)
uv run pipeline ingest-decks --path ./decks

# Agent 2: pulls from whatever's configured in COMPETITOR_SOURCES
uv run pipeline scan-competitors

# Agent 3: generate drafts
uv run pipeline generate --platform all --count 3
uv run pipeline generate --platform linkedin --count 5

# Or run all three in sequence
uv run pipeline run-all --deck-path ./decks --platform all --count 3

# Human review loop -- nothing publishes automatically
uv run pipeline review
uv run pipeline approve <post-id>
uv run pipeline reject <post-id> --note "too close to competitor X's angle"
```

Agent 3 also writes `output/sample_mockup.svg` on each run -- a
self-contained SVG mockup of the first post generated, applying the brand
system (see below) end-to-end. Open it in a browser as a sanity check that
the palette/typography/texture are rendering as intended.

## Brand system

Every `image_brief` Agent 3 writes is required to cite Bellforth's actual
visual identity (distilled from the homepage: deep navy `#1C1C4E`, accent
purple `#3B1E6D`, pale lavender background `#F4F3F7`, a faint topographic
contour-line texture, bold declarative black sans-serif headlines, generous
whitespace). This is enforced in two layers: the system prompt instructs
the LLM to include it, and `ensure_brand_system_in_brief()` in
`pipeline/agents/content_gen.py` deterministically appends the brand line
if any of the three hex codes are missing from the model's output -- so
brand drift in an `image_brief` is not possible even if the LLM forgets.

## Adding a new competitor source

Sources implement one method. To add one:

1. Subclass `CompetitorSource` in `src/pipeline/sources/` (see
   `rss_source.py` / `manual_source.py` for reference):

   ```python
   from pipeline.sources.base import CompetitorSource, RawPost

   class MySource(CompetitorSource):
       def fetch_posts(self) -> list[RawPost]:
           ...  # return a list[RawPost]
   ```

2. Add a new `type` literal to `CompetitorSourceConfig` in
   `src/pipeline/config.py`.
3. Register it in `build_source()` in
   `src/pipeline/agents/competitor_scan.py`.
4. Add an entry to `COMPETITOR_SOURCES` in `.env` (a JSON list), e.g.:

   ```json
   {"name": "My Source", "type": "my_type", "enabled": true, "some_field": "..."}
   ```

### Compliance note (ToS)

This project **intentionally does not scrape social platforms** (LinkedIn,
X, Facebook, etc.) directly. Doing so typically violates those platforms'
Terms of Service, and brittle scrapers break constantly anyway. Instead,
Agent 2 defaults to two compliant sources:

- **RSS/Atom feeds** (`RSSSource`) -- many firms syndicate their
  insights/newsletters publicly for machine consumption (e.g. Deloitte
  Insights, McKinsey Insights). `robots.txt` is checked before every fetch.
- **Manual import** (`ManualSource`) -- a local JSON/CSV file you (or a
  separate, properly-licensed export/listening tool) populate by hand.

To integrate an official, credentialed API (e.g. the LinkedIn Marketing
API once you have partner access), see the `# TODO(official-api-
integration)` block in `src/pipeline/sources/base.py` for the exact
extension points.

## Web dashboard (REST API)

`src/pipeline/api/` is a FastAPI layer that exposes the pipeline's data over REST for the
Next.js review dashboard in `../frontend`. It reuses the existing SQLAlchemy session and
models directly -- no separate schema, no data duplication.

```bash
uv run uvicorn pipeline.api.app:app --reload --port 8000
```

Endpoints: `GET /api/decks`, `GET /api/decks/{id}` (includes insights), `GET
/api/competitor-posts` (filter by `competitor`/`platform`), `GET /api/generated-posts` (filter
by `status`), `PATCH /api/generated-posts/{id}` (edit `post_copy`), `POST
/api/generated-posts/{id}/approve`, `POST /api/generated-posts/{id}/reject` (body:
`review_notes`), `GET /api/generated-posts/{id}/mockup` (the sample SVG mockup, if Agent 3
generated one for that post), `POST /api/pipeline/run`, `GET /api/stats`. CORS is open to
`http://localhost:3000` for the frontend dev server. Interactive docs at
`http://localhost:8000/docs` once running.

See `../frontend/README.md` for running the dashboard itself.

## Testing

```bash
uv run pytest              # full suite
uv run pytest --cov=pipeline   # with coverage
```

All tests run against a temp SQLite DB and a mocked LLM client (`mock=True`
-- no network calls, no API key required, no cost). `tests/conftest.py`
provides the `session_factory` and `mock_llm` fixtures every agent test
uses; `mock_llm.queue_mock_response(json_str)` queues canned LLM responses
in order.

## Project layout

```
src/pipeline/
├── config.py            # pydantic-settings, reads .env
├── db/
│   ├── models.py         # SQLAlchemy models (Deck, DeckInsight, CompetitorPost, GeneratedPost)
│   ├── session.py        # engine + session factory
│   └── migrations/       # Alembic
├── agents/
│   ├── base.py            # shared Agent ABC + AgentResult
│   ├── deck_intake.py      # Agent 1
│   ├── competitor_scan.py  # Agent 2
│   └── content_gen.py      # Agent 3
├── sources/
│   ├── base.py            # CompetitorSource interface + RawPost
│   ├── rss_source.py
│   └── manual_source.py
├── llm/
│   └── client.py          # Anthropic wrapper: retry, strict-JSON, mock mode
├── api/
│   ├── app.py              # FastAPI app + CORS
│   ├── deps.py              # request-scoped DB session dependency
│   ├── schemas.py            # Pydantic response schemas (mirror db/models.py)
│   └── routers/               # decks, competitor_posts, generated_posts, pipeline, stats
├── orchestrator.py        # Pipeline class: run stages in order or independently
└── cli.py                 # typer CLI

../frontend/                # Next.js review dashboard (see ../frontend/README.md)
```
