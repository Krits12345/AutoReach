# Automated Outreach Pipeline

A fully automated cold-outreach engine. You type **one** company domain; the
system sources lookalike companies, finds their decision-makers, resolves
verified work emails, and sends each a personalized outreach email — with **zero
humans in the loop** after the initial input, save for one safety confirmation
before anything actually sends.

```
                         ONE HUMAN INPUT
                          company.domain
                               │
        ┌──────────────────────┼───────────────────────┐
        ▼                      ▼                        ▼
  ┌───────────┐   domains  ┌───────────┐  LinkedIn  ┌────────────┐  emails  ┌─────────┐
  │ 1. Ocean  │ ─────────► │ 2.Prospeo │ ─────────► │3.Eazyreach │ ───────► │ 4.Brevo │
  │  lookalike│            │ decision- │   URLs     │  resolve   │          │  send   │
  │ companies │            │  makers   │            │  emails    │          │ outreach│
  └───────────┘            └───────────┘            └────────────┘          └─────────┘
        └──── each stage's output is the next stage's input — no manual handoffs ────┘
```

---

## Quickstart

```bash
pip install -r requirements.txt

# See the entire pipeline run end-to-end, offline, with no API keys:
python -m outreach run stripe.com --mock

# Real run: copy the env template, add your keys, then go:
cp .env.example .env        # (Windows: copy .env.example .env)
python -m outreach run acme.com
```

The `--mock` run is the fastest way to understand the system: it exercises the
**real** stage, parsing, dedup, filtering, and email-rendering code against
canned vendor responses, so nothing is faked except the network.

---

## What it does, stage by stage

| # | Stage | Vendor | Input → Output |
|---|-------|--------|----------------|
| 1 | Source lookalike companies | **Ocean.io** | seed domain → similar company domains |
| 2 | Find decision-makers | **Prospeo** | company domain → C-suite / VP + LinkedIn URLs |
| 3 | Resolve work emails | **Eazyreach** | LinkedIn URL → verified work email |
| 4 | Send outreach | **Brevo** | email → personalized message sent |

Each stage is one self-contained module in [outreach/stages/](outreach/stages/);
[pipeline.py](outreach/pipeline.py) chains them so every output feeds the next.

---

## Usage

```bash
python -m outreach run <domain> [options]
```

| Option | Purpose |
|--------|---------|
| `--mock` | Run offline with canned data — no keys, no credits spent. |
| `--dry-run` | Run stages 1–3, preview the plan and a sample email, but **never send**. |
| `--sandbox` | Hit the real APIs, but tell Brevo to drop the email (`X-Sib-Sandbox`). |
| `--yes` | Skip the confirmation prompt (for unattended runs). |
| `--max-companies N` | Cap lookalike companies sourced (default 10). |
| `--per-company N` | Cap decision-makers per company (default 3). |
| `--out DIR` | Where to write the run artifact JSON (default `./runs`). |

Every run writes a JSON artifact to `runs/` recording every company, prospect,
email status, and error — so a run is fully auditable after the fact.

---

## The safety checkpoint

Before a single email fires, the pipeline **stops** and prints the full outreach
plan (who, what title, what email) plus a rendered sample email, then asks for
confirmation:

```
┌───┬───────────────┬───────────────────┬──────────────┬────────────────────┐
│ # │ Name          │ Title             │ Company      │ Email              │
├───┼───────────────┼───────────────────┼──────────────┼────────────────────┤
│ 1 │ Maya Krishnan │ Chief Exec Officer│ northwind.io │ maya@northwind.io  │
└───┴───────────────┴───────────────────┴──────────────┴────────────────────┘

Send 1 emails now? [y/N]
```

This is the deliberate human-in-the-loop gate the brief asks for. The run is
split into a read-only `gather()` phase (stages 1–3) and a `send()` phase
(stage 4); the checkpoint sits between them, so the system can never email
someone you haven't seen.

---

## How it maps to the evaluation criteria

| Criterion | Where it lives |
|-----------|----------------|
| **Runs end to end** | One command, four stages, zero manual steps — [pipeline.py](outreach/pipeline.py). |
| **Integrations done right** | Per-vendor auth headers, pagination (Ocean's `searchAfter` cursor), 429/5xx retry with `Retry-After` — [http_client.py](outreach/http_client.py), [stages/](outreach/stages/). |
| **Clean, modular code** | One stage = one module with one public method. The 3 data classes in [models.py](outreach/models.py) are the entire inter-stage contract. |
| **Resilient to messy data** | Missing contacts, undeliverable emails, and a single company's API failure are recorded and skipped, never fatal. Defensive response parsing in [normalize.py](outreach/normalize.py). |
| **Good judgment** | Mandatory pre-send checkpoint, dry-run / sandbox / mock modes, dedup, sensible caps, secrets in `.env`. |
| **Sharp email copy** | Short, specific, personalized with name + company + seed peer — [email_copy.py](outreach/email_copy.py). |

---

## Resilience details

- **Retries & rate limits** — one shared HTTP client retries `429`/`5xx` with
  exponential backoff, honouring a `Retry-After` header; client errors (bad key,
  404) fail fast instead of looping.
- **Partial failures** — if Prospeo fails for one company, that company is
  skipped and the run continues; the error is captured in the artifact.
- **Undeliverable / missing emails** — Eazyreach lookups never raise; a prospect
  with no resolvable email is simply excluded from the send and counted as
  skipped.
- **De-duplication** — companies dedup by normalized domain; people dedup by
  email (falling back to LinkedIn URL), so the same person sourced via two
  companies is only emailed once.
- **Defensive parsing** — vendors spell fields differently (`linkedin` vs
  `linkedin_url`, `domain` vs `website`); [normalize.py](outreach/normalize.py)
  accepts whichever arrives.

---

## Project structure

```
outreach/
├── __main__.py        # python -m outreach
├── cli.py             # argparse, Rich output, the safety checkpoint
├── pipeline.py        # orchestrates the four stages (gather → send)
├── config.py          # all settings from env / .env
├── models.py          # Company, Prospect — the inter-stage contract
├── http_client.py     # shared retry/backoff/rate-limit HTTP client
├── normalize.py       # defensive response-field readers
├── email_copy.py      # the personalized outreach template
├── mock_data.py       # offline MockHttpClient for --mock
└── stages/
    ├── ocean.py       # 1. lookalike companies
    ├── prospeo.py     # 2. decision-makers
    ├── eazyreach.py   # 3. email resolution
    └── brevo.py       # 4. send
tests/
└── test_pipeline.py   # end-to-end via the mock client (no keys needed)
docs/
└── assignment.pdf     # the original brief
```

---

## Configuration

Copy `.env.example` to `.env` and fill in:

```
OCEAN_API_KEY=...
PROSPEO_API_KEY=...
EAZYREACH_API_KEY=...
BREVO_API_KEY=...
SENDER_NAME=Your Name
SENDER_EMAIL=you@yourdomain.com   # must be a verified Brevo sender
```

API base URLs are also overridable in `.env` — so if a vendor changes a path you
fix one line instead of touching code.

> **Note on endpoints.** Auth headers and request bodies follow each vendor's
> public docs (Prospeo `X-KEY` + `POST /domain-search`; Brevo `api-key` +
> `POST /v3/smtp/email`; Ocean.io bearer token + lookalike search with a
> `searchAfter` cursor). Eazyreach has no public API reference, so its request
> shape is isolated to one constant in [stages/eazyreach.py](outreach/stages/eazyreach.py)
> and its base URL lives in `.env` — confirm both against your account before a
> live run. Because parsing is defensive, minor field-name differences are
> absorbed automatically.

---

## Testing

```bash
python -m pytest            # or: python tests/test_pipeline.py
```

The suite runs the full pipeline through the offline mock client and asserts the
behaviours that matter: domain normalization, decision-maker filtering, prospect
de-duplication, send bookkeeping, and email personalization — all without API
keys.

---

## Design notes

- **Two-phase run.** `gather()` is read-only; `send()` is the only outward-facing
  step. Splitting them is what makes the safety checkpoint trustworthy.
- **HTTP concerns in one place.** Retries, backoff, timeouts, and rate-limit
  handling are written once in `http_client.py` and shared by all four stages.
- **The mock plugs in at the HTTP layer**, not by stubbing stages — so the demo
  runs the same code path as production.
- **Secrets never touch code.** Everything sensitive comes from the environment.
