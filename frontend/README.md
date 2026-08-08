# Bellforth Content Pipeline — Review Dashboard

A Next.js dashboard for reviewing, approving, rejecting, and browsing everything the
[bellforth-content-pipeline](../bellforth-content-pipeline) backend produces: ingested decks
and their extracted marketing intelligence, scanned competitor posts, and AI-generated social
post drafts. Styled to match the Bellforth site's brand system (navy `#1C1C4E` / purple
`#3B1E6D` / pale lavender `#F4F3F7`, topographic contour texture, bold declarative headlines).

Nothing here publishes anything -- approve/reject only change a post's status in the database.

## Stack

- **Next.js 16** (App Router), TypeScript
- **Tailwind CSS v3** with brand theme tokens in `tailwind.config.ts`
- **shadcn/ui**-style components (hand-maintained in `components/ui/`, Radix primitives)
- **TanStack Query** (React Query) for all data fetching/mutations
- Talks to the FastAPI layer at `../bellforth-content-pipeline/src/pipeline/api/`

## Running it

You need both the backend and this frontend running.

**1. Start the FastAPI backend** (from the `bellforth-content-pipeline` directory):

```bash
cd ../bellforth-content-pipeline
source .venv/bin/activate   # or: uv sync && source .venv/bin/activate
uvicorn pipeline.api.app:app --reload --port 8000
```

**2. Start this frontend:**

```bash
cd frontend
npm install
cp .env.local.example .env.local   # defaults to http://localhost:8000, adjust if needed
npm run dev
```

Open [http://localhost:3000](http://localhost:3000). The dashboard will show empty/loading
states gracefully if the backend isn't reachable yet -- check the top banner and page bodies
for connection status.

### Pointing at a different API URL

Set `NEXT_PUBLIC_API_URL` in `.env.local` (see `.env.local.example`). This is read at build
time and baked into the client bundle, so restart `next dev` after changing it.

### Running both together for local dev

Two terminals is simplest (as above). If you prefer one command, something like this works
from the repo root:

```bash
(cd bellforth-content-pipeline && source .venv/bin/activate && uvicorn pipeline.api.app:app --reload --port 8000) &
(cd frontend && npm run dev)
```

## Project structure

```
frontend/
├── app/
│   ├── layout.tsx          # root layout: BrandBanner + BrandNav + BrandFooter + providers
│   ├── page.tsx             # Dashboard
│   ├── decks/page.tsx        # Ingested Decks (table + detail drawer)
│   ├── competitors/page.tsx  # Competitor Posts (filterable list)
│   └── posts/page.tsx        # Generated Posts (the core review screen)
├── components/
│   ├── brand/                # Bellforth-specific: BrandBanner, BrandNav, BrandFooter,
│   │                          # TopographicBackground, StatCard, PostCard, ThemeChip, etc.
│   └── ui/                   # shadcn/ui-style primitives (Button, Card, Dialog, Sheet, ...)
├── lib/
│   ├── api.ts                 # fetch wrapper, one function per backend endpoint
│   ├── hooks.ts                # React Query hooks wrapping api.ts
│   ├── types.ts                 # TypeScript mirrors of the backend's Pydantic schemas
│   └── query-provider.tsx       # QueryClientProvider
└── tailwind.config.ts          # brand-navy / brand-purple / brand-bg theme tokens
```

## Brand theme

Colors live as CSS variables in `app/globals.css` (plain `H S% L%` triplets, consumed as
`hsl(var(--token))` in `tailwind.config.ts`) plus three raw hex utilities for cases that need
the literal brand color rather than a semantic token:

- `bg-brand-navy` / `text-brand-navy` -- `#1C1C4E`
- `bg-brand-purple` / `text-brand-purple` -- `#3B1E6D` (also wired as the shadcn `primary`
  token, so every default-variant `<Button>` is a purple pill automatically)
- `bg-brand-bg` -- `#F4F3F7`

`<TopographicBackground />` renders the faint contour-line texture as an absolutely-positioned
SVG pattern; use it inside a `relative` container behind your content.

## Type sync with the backend

`lib/types.ts` is a hand-maintained mirror of `pipeline/api/schemas.py` -- there's no codegen
step. If you add/rename a field on a backend Pydantic schema, update the matching TypeScript
interface here too.

## Testing changes

```bash
npx tsc --noEmit   # type-check
npx eslint .        # lint
npm run build        # full production build (catches most integration issues)
```

There's no component test suite yet -- verification today is type-check + build + manual
review against a running backend.
