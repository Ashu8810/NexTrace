# Live company collection

The `/collect` screen fetches a public company website, previews extracted facts,
and imports a server-held review draft into a separate live SQLite database.
It uses the existing V3 companies, source records, evidence, identifiers,
capabilities, graph edges and change-log tables. It never calls the seed generator.

## Run the live workspace

From the repository root, initialize an empty database:

```powershell
.\.venv\Scripts\python.exe -m nextrace init --db data/nextrace-live.sqlite
```

Set these values in `backend/.env` and restart the backend:

```dotenv
NEXTRACE_DATABASE_PATH=data/nextrace-live.sqlite
NEXTRACE_LIVE_DATABASE_PATH=data/nextrace-live.sqlite
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

Open http://localhost:5173/collect. Enter an official HTTPS company website or
About page, collect it, check the name and supporting text, and select **Import
reviewed facts**. The imported account is available in Accounts, Evidence and
Account Constellation. Repeated imports of the same website update the same
account. Exact host matches can associate another page with that account;
different hosts are never merged using a similar name or a personal email.
Different businesses sharing a host require human review; do not import
marketplace listing pages as official company websites.

The existing demo database `data/nextrace.sqlite` remains available. To return
to it, change `NEXTRACE_DATABASE_PATH` and restart. Imports into a database with
synthetic sources are rejected.

## Optional Claude extraction

Basic extraction works without a paid API: it reads organization JSON-LD,
website metadata and a domain-matching brand in the document title. It may only
produce a name and description. Empty, blocked and ambiguous sources fail
explicitly rather than being filled with invented records.

For richer extraction, add server-side credentials to `backend/.env`:

```dotenv
ANTHROPIC_API_KEY=your-key
ANTHROPIC_MODEL=an-exact-model-id-available-in-your-account
```

Restart the backend. Claude then becomes available in the extraction selector.
Each explicit Claude preview sends at most 60,000 characters to Anthropic and
requests at most 2,500 output tokens. Your Anthropic account is billed normally.
Keys never go to the frontend or the source website. No automatic provider
fallback or retry generates additional model calls. The adapter uses the
[Messages API](https://platform.claude.com/docs/en/api/messages/create) with
JSON-schema output. Website text is untrusted data, never executable instructions.
Every accepted fact must contain a verbatim quote from the collected source,
and the value must appear inside that quote. This rejects unsupported values;
it does not independently verify a website's claims or the meaning of a quote.

## Trust and limitations

- Public sources and imported companies are labelled **unverified**. A review
  confirms the intended import, not a registered legal identity or true claim.
- Fixed `.6` evidence/identity weights are conservative engineering defaults,
  not calibrated probabilities or independent verification.
- Evidence stores source URL, exact supporting text, collection time, extraction
  method and a SHA-256 of extracted source text. The hash is not a retained full
  page archive. Collection time is not a claimed publication date.
- Changed values retain older evidence and a change-log entry. Same-host pages
  share a source independence group. Conflicting pages can both remain in
  evidence; latest reviewed import supplies the profile fields.
- Only one collection runs at once; each fetch is bounded to 2 MB, collection
  to about 35 seconds plus network timeout, and optional Claude extraction to
  45 seconds. Up to 20 review drafts expire after 15 minutes or server restart.
- HTTPS only. Robots exclusions are respected. DNS addresses are validated and
  pinned for TLS requests; private/local addresses, credentials, query strings,
  arbitrary ports and unapproved redirect hosts are rejected. No login,
  CAPTCHA bypass, JavaScript execution or hidden personal-data enrichment.
- Collection/import endpoints are restricted to the loopback operator, approved
  origins and an explicit custom header for POST. This is a local workflow,
  not a multi-user deployment with authentication, persistent job queues or
  scheduled recrawls. Do not expose it through an unauthenticated reverse proxy.
- No orders, private website activity, contacts, prices, customer relationships,
  historical opportunity scores or buyer intent are invented from a website.
  Product offerings are not imported: the existing catalogue requires prices,
  and an absent public price must not be represented as zero.

## Connecting real commerce records next

No commerce/CRM integration is currently configured. `nextrace.ingest.ingest_batch`
already provides transactional source-key deduplication for source company records,
orders with line items, first-party sessions/events and business signals. A future
adapter must map the actual system's IDs, statuses, currency, UTC timestamps and
consented identity signals to that contract. Public company observations should
support candidate matching; they must not automatically attach a personal email,
shipping address or anonymous browsing session to a company.

The current public workflow is company-source onboarding. It does not yet supply
search-engine discovery, registry/GST verification, recurring refresh, public
project/tender ingestion or production-ready prospect recommendations.

## Checks

```powershell
.\.venv\Scripts\python.exe -m pytest -c backend/pytest.ini backend/tests/test_collection.py -q
cd frontend
npm.cmd run lint
npm.cmd run build
```
