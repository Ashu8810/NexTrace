"""Verify Phase 5 preservation and record actual completed check results.

Requires this workspace's captured pre-implementation baseline and run logs.
Never stages, commits, pushes, updates tests, or opens a writable database.
"""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import socket
import sqlite3
import subprocess
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / 'backend/.pytest_cache/phase5'
BASELINE = json.loads((CACHE/'baseline.json').read_text(encoding='utf8'))


def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def git(*args): return subprocess.check_output(['git', *args], cwd=ROOT)


def write(name, body):
    (ROOT/'docs'/name).write_text(json.dumps(body, indent=2)+'\n', encoding='utf8')


# The pre-existing API suite generates this old report; preserve incoming bytes.
artifact = 'docs/PHASE_3B_LIVE_TRAJECTORY.json'
copy = CACHE/'copies/PHASE_3B_LIVE_TRAJECTORY.json'
assert sha(copy) == BASELINE['files'][artifact]
if sha(ROOT/artifact) != sha(copy): (ROOT/artifact).write_bytes(copy.read_bytes())
index = hashlib.sha256(git('diff', '--cached', '--binary')).hexdigest()
assert index == BASELINE['index_sha256']
protected = {p: {'before': h, 'after': sha(ROOT/p)} for p, h in BASELINE['protected'].items()}
assert len(protected) == 31 and all(v['before'] == v['after'] for v in protected.values())
databases = {}
schemas = []
for name, before in BASELINE['databases'].items():
    assert sha(ROOT/name) == before
    with sqlite3.connect((ROOT/name).resolve().as_uri()+'?mode=ro', uri=True) as db:
        db.execute('PRAGMA query_only=ON')
        integrity = [r[0] for r in db.execute('PRAGMA integrity_check')]
        fk = list(db.execute('PRAGMA foreign_key_check'))
        version = db.execute('PRAGMA user_version').fetchone()[0]
        schema = list(db.execute("SELECT type,name,tbl_name,sql FROM sqlite_master WHERE sql IS NOT NULL ORDER BY type,name"))
        tables = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
        counts = {t: db.execute('SELECT COUNT(*) FROM "'+t.replace('"','""')+'"').fetchone()[0] for t in tables}
    assert integrity == ['ok'] and not fk and version == 3 and sha(ROOT/name) == before
    schemas.append(schema)
    databases[name] = {'before_sha256': before, 'after_sha256': sha(ROOT/name), 'byte_identical': True,
                       'integrity': integrity, 'foreign_key_violations': fk, 'user_version': version,
                       'schema_sha256': hashlib.sha256(json.dumps(schema).encode()).hexdigest(), 'table_counts': counts}
assert schemas[0] == schemas[1]
allowed = {'backend/app/main.py', 'backend/tests/test_api.py', 'frontend/src/App.tsx',
           'frontend/src/components/AppShell.tsx', 'frontend/tests/browser/workspace.spec.ts'}
changes = {p: {'before': h, 'after': sha(ROOT/p)} for p, h in BASELINE['files'].items() if sha(ROOT/p) != h}
assert set(changes) == allowed, f'Unexpected existing-file change set: {set(changes)}'
with urlopen('http://127.0.0.1:8000/openapi.json', timeout=30) as response: current = json.load(response)
assert len(current['paths']) == 31
for path, definition in BASELINE['openapi']['paths'].items():
    assert current['paths'][path] == definition, path
for name, definition in BASELINE['openapi']['components']['schemas'].items():
    assert current['components']['schemas'][name] == definition, name
exported = json.loads((ROOT/'docs/LEAD_DISCOVERY_SCHEMAS.json').read_text(encoding='utf8'))
for path, definition in exported['paths'].items(): assert current['paths'][path] == definition
for name, definition in exported['components']['schemas'].items(): assert current['components']['schemas'][name] == definition
restricted = [str(p.relative_to(ROOT)).replace('\\','/') for folder in ['data/geography/restricted-soi', 'docs/phase4-screenshots']
              for p in (ROOT/folder).rglob('*') if p.is_file()]
tracked = git('ls-files', '--', 'data/geography/restricted-soi', 'docs/phase4-screenshots').decode().splitlines()
staged = git('diff', '--cached', '--name-only', '--', 'data/geography/restricted-soi', 'docs/phase4-screenshots').decode().splitlines()
assert not tracked and not staged
for name in restricted: assert subprocess.run(['git', 'check-ignore', '-q', name], cwd=ROOT).returncode == 0
ports = {}
for port in [8000, 5173, 8002, 8003, 5174]:
    try:
        with socket.create_connection(('localhost', port), timeout=.3): ports[str(port)] = True
    except OSError: ports[str(port)] = False
assert ports == {'8000': True, '5173': True, '8002': False, '8003': False, '5174': False}
with urlopen('http://127.0.0.1:8000/api/territories/overview', timeout=30) as response: restored = json.load(response)
assert restored['metrics']['company_count'] == 110 and restored['as_of'] == '2026-11-28T00:00:00Z'
checks = [
    ('backend', '417 passed', 'python -m pytest backend/tests -q'),
    ('existing-api', 'pass 42', 'npm run test:api'),
    ('territory-api', 'pass 10', 'node --test scripts/territory.integration.mjs'),
    ('leads-api', 'pass 10', 'node --test scripts/leads.integration.mjs'),
    ('tooling', '12 passed', 'python -m pytest enhancement/tests -q'),
    ('existing-browser', '69 passed', 'npx playwright test'),
    ('territory-browser', '14 passed', 'npx playwright test --config playwright.territory.config.ts'),
    ('leads-browser', '11 passed', 'npx playwright test --config playwright.leads.config.ts'),
    ('lint', 'eslint .', 'npm run lint'), ('build', 'built in', 'npm run build'),
    ('types', '', 'node scripts/generate-lead-types.mjs --check'),
    ('capture', 'Captured four actual', 'node scripts/capture-phase5.mjs'),
    ('http', 'Supplier:', 'python backend/scripts/verify_phase5_http.py'),
]
runs = []
for name, token, command in checks:
    log = CACHE/(name+'.log')
    result = json.loads((CACHE/(name+'.result.json')).read_text(encoding='utf-8-sig'))
    content = log.read_text(encoding='utf8', errors='replace')
    assert result['exit_code'] == 0 and token in content, 'Unresolved final verification: '+name
    runs.append({'command': command, 'exit_code': 0, 'log': str(log.relative_to(ROOT)).replace('\\','/'),
                 'log_sha256': sha(log), 'tail': content.splitlines()[-10:]})
baseline_log = (CACHE/'baseline-backend.log').read_text(encoding='utf8', errors='replace')
assert '388 passed' in baseline_log
http = json.loads((ROOT/'docs/PHASE_5_HTTP_VERIFICATION.json').read_text(encoding='utf8'))
assert all(r['status'] == 200 for r in http['requests'])
captures = json.loads((ROOT/'docs/phase5-screenshots/capture-results.json').read_text(encoding='utf8'))
assert captures['screenshots'] == 4 and not captures['errors'] and not captures['restricted_geometry_included']
created = set(p for p in git('ls-files', '--cached', '--others', '--exclude-standard', '-z').decode().split('\0') if p)-BASELINE['files'].keys()
created.update({'PHASE_5_REPORT.txt', 'docs/PHASE_5_PRESERVATION.json', 'docs/PHASE_5_VERIFICATION.json'})
preservation = {'captured_at': datetime.now(timezone.utc).isoformat(), 'baseline_captured_at': BASELINE['captured_at'],
    'baseline_head': BASELINE['head'], 'baseline_test_result': '388 backend tests passed before implementation',
    'databases': databases, 'protected_file_count': 31, 'protected_files': protected, 'all_protected_byte_identical': True,
    'preexisting_files_checked': len(BASELINE['files']), 'intentional_existing_changes': changes,
    'all_other_existing_staged_and_unstaged_work_preserved': True,
    'git_index': {'before_sha256': BASELINE['index_sha256'], 'after_sha256': index, 'unchanged': True},
    'restored_old_generated_artifact': artifact, 'old_openapi_paths_identical': 27, 'old_openapi_schemas_identical': 157,
    'new_paths': sorted(set(current['paths'])-BASELINE['openapi']['paths'].keys()), 'new_files': sorted(created),
    'restricted_files_checked': restricted, 'restricted_tracked': tracked, 'restricted_staged': staged,
    'restricted_source_display_and_phase4_screenshots_ignored': True,
    'service_ports_after_cleanup': ports, 'restored_port8000_dataset': 'data/nextrace_demo.sqlite',
    'restored_port8000_reference': restored['as_of'], 'permanent_defaults_changed': False,
    'engine_or_migrations_changed': False, 'git_stage_commit_or_push_performed': False}
verification = {'captured_at': datetime.now(timezone.utc).isoformat(), 'runs': runs,
    'final_pass_counts': {'backend': 417, 'existing_api': 42, 'territory_http': 10, 'leads_http': 10,
                          'existing_chromium': 69, 'territory_chromium': 14, 'leads_chromium': 11, 'dataset_tooling': 12},
    'remaining_failures': [], 'live_http': http['summary'], 'live_http_requests': len(http['requests']),
    'legacy_score_audit': http['legacy_score_audit'],
    'screenshots': [{'path': str(p.relative_to(ROOT)).replace('\\','/'), 'sha256': sha(p)} for p in sorted((ROOT/'docs/phase5-screenshots').glob('*.png'))],
    'visual_review': 'All four actual enhanced-data screenshots visually reviewed. No restricted map geometry is included.',
    'initial_failures_and_resolution': [
        'New precision-test fixture violated the existing line-arithmetic CHECK; corrected fixture values without changing constraints.',
        'New retry test used Retry rather than the existing Try again label; corrected the locator.',
        'React compiler rejected JSON parse-based callback memoization; filters now follow the existing memoized-query pattern.',
        'Contended geography/screenshot runs timed out; incomplete/failed initial runs were superseded by complete serial browser/capture runs without relaxing assertions.',
        'First complete existing Chromium run: 68 passed, one context-teardown timeout in stalled trajectory test; superseded by complete serial rerun.'
    ], 'preservation_manifest': 'docs/PHASE_5_PRESERVATION.json'}
write('PHASE_5_PRESERVATION.json', preservation)
write('PHASE_5_VERIFICATION.json', verification)
examples = json.loads((ROOT/'docs/LEAD_DISCOVERY_HTTP_EXAMPLES.json').read_text(encoding='utf8'))['enhanced']
supplier_metrics = {v['supplier_id']: v['metrics'] for k, v in examples.items() if k.startswith('/api/leads/overview?')}
company_rows = [v['company'] for k, v in examples.items() if k.split('?')[0].rsplit('/', 1)[1].isdigit()]
report = [
    'NexTrace — Phase 5: Complete Lead Discovery',
    'Implementation and final verification — 29 November 2026 (Asia/Calcutta)', '',
    'DELIVERED',
    'Completed the combined backend/frontend milestone at /leads. The existing sidebar',
    'now opens live supplier-catalogue discovery, not a placeholder. No Phase 6 workflow,',
    'new numerical scoring engine, persisted evaluation, migration, ingestion, dependency,',
    'authentication, deployment, Git staging, commit or push was introduced.', '',
    'GET /api/leads/metadata — actual supplier/catalogue/geographic/filter choices',
    'GET /api/leads/overview — complete considered-company and relationship counts',
    'GET /api/leads — bounded, sorted, paginated company results',
    'GET /api/leads/{company_id} — selected-company reasons, products, requirements,',
    'signals, retained supplier inference, focal evidence and workspace navigation', '',
    'All 27 existing path definitions and 157 Phase 4 schemas remain identical.',
    'The API test now verifies exactly 31 paths while retaining both the original',
    '20-path/138-schema and Phase 4 27-path/157-schema compatibility assertions.', '',
    'DISCOVERY AND CLASSIFICATION',
    'Actual current offerings constrain supplier/product/category selection. Multiple',
    'products and categories form a union inside that supplier catalogue; no selection',
    'means its full catalogue. Industry/state/city/search/relationship filters apply.',
    'Supplier changes reset incompatible catalogue choices. Pagination/sorting, pinned',
    'UTC reference, loading/error/retry/empty states and stale-response cancellation work.',
    'A selected-account panel shows supporting reasons, product observations, eligible',
    'and ineligible signals, inferred requirements, stored scores, evidence and links.', '',
    'Default results require selected-product support: a completed known-supplier',
    'purchase, observed engagement, applicable requirement, or retained matching',
    'supplier-specific suggestion. Missing purchases alone never qualify a company.',
    'Unsupported and relationship-only companies can be explicitly reviewed via all',
    'accounts. Overview counts cover considered candidates before that population',
    'restriction; totals are complete and independent of pagination.', '',
    'Completed selected-supplier customers, recorded order-only context, competing',
    'supplier customers, engagement, requirements, retained suggestions, unconfirmed',
    'seller attribution and insufficient support are distinct overlapping labels.',
    'Only paid/fulfilled orders on trusted canonical links establish completed',
    'transactions. Relationship labels use complete product history; matching-product',
    'counts remain separate. Selected-supplier value uses matching line subtotals,',
    'exact decimal-string paise and separate currencies. Unknown sellers do not prove',
    'absence of an existing relationship. Browsing is not demand; category matches',
    'are inferred possibilities requiring confirmation of technical suitability.', '',
    'ENGINE REUSE AND RANKING LIMITATIONS',
    'Reviewed analytics, pathfinder, projects, freshness, provenance, models and graph.',
    'The original analytics.leads is read-only but excludes any supplier order, excludes',
    'unknown-seller histories, requires peer and fresh external support, and is not',
    'catalogue scoped. Its legacy score remains supplier-unattributed. It would miss',
    'actual engaged accounts 17 and 21. It is not reused as the sole complete selector.',
    'The adapter reuses Territory bulk attribution, original signal_state/requirement',
    'eligibility and the existing AccountContext evidence allowlist. No intelligence',
    'engine source was modified or replaced with a new scoring formula.', '',
    'Default ordering groups requirement/engagement/stored-suggestion/completed-customer',
    'support, then stable company name/ID. No new score or aggregate confidence exists.',
    'Stored Pathfinder score/rank/confidence remain unchanged and explicitly refer to',
    'their whole retained supplier request snapshot, not the selected subset. Latest',
    'applicable evaluation per request uses business cutoff, recording time and ID.',
    'Later recording time is displayed separately. No persisted evaluation is executed.',
    f"Legacy score audit: {http['legacy_score_audit']['active_headers']} active headers; "
    f"{http['legacy_score_audit']['classifications']}; median {http['legacy_score_audit']['median']}, "
    f"p95 {http['legacy_score_audit']['p95']}, maximum {http['legacy_score_audit']['maximum']}.",
    'Fixed weights multiplied by identity confidence do not renormalize absent/decayed',
    'components, explaining low concentration. Thresholds and scores are unchanged;',
    'low legacy classifications do not gate this discovery workflow.', '',
    'ACTUAL ENHANCED DEMONSTRATION — 2026-11-28T00:00:00Z',
]
for supplier, metrics in sorted(supplier_metrics.items()):
    report.append(f'Supplier {supplier}: {metrics}')
for row in company_rows:
    report.append(f"Company {row['company_id']} — {row['legal_name']}: {row['relevance']}; "
                  f"{', '.join(row['classifications'])}; {row['event_count']} selected-product events, "
                  f"{row['requirement_match_count']} applicable matches, "
                  f"{row['selected_supplier_completed_orders']} selected-supplier completed orders, "
                  f"{row['competitor_completed_orders']} other-supplier completed orders.")
report += [
    'These are live API records, not reused fixture labels. Company 65 is both an',
    'existing 677 customer and a competing-supplier customer. Company 41 conflicting',
    'projects do not support requirements. Accounts 29 and 49 lack actionable context',
    'and are excluded by default. Account 21 engagement/suggestion is separate from',
    'its expired signal. Product 97/1083, a multi-product union, Sensors, Aerospace,',
    'Tamil Nadu/Chennai, historical cutoff and unmatched search examples are retained.', '',
    'EVIDENCE, GEOGRAPHY AND PRIVACY',
    'Only selected detail constructs account provenance; summaries never load all',
    'candidate graphs. Every offered evidence ID intersects the existing account/time',
    'allowlist. The unchanged native evidence modal handles redaction/focus/closure.',
    'No raw identity, contact, device, IP or arbitrary source payload was added.',
    'Territory links preserve supplier/geography/industry/reference and a single',
    'product where representable. Multi-product unions open broader catalogue context.',
    'No new mapping framework, map asset import or local-map opt-in default was added.',
    'Restricted SOI source/display geometry and Phase 4 map screenshots remain ignored,',
    'untracked and unstaged. The four Phase 5 captures show no restricted geometry.', '',
    'Bounded Territory tables remain in use; additionally at most 200 effective products',
    'and 20 stored score records/company are supported. Selected detail has explicit',
    'evidence/revision/graph/identity table work guards and returns at most 50 signals,',
    '100 requirement matches and 100 scoped evidence references. Exceeded work is 503.',
    'Current identity/catalogue/source/location knowledge is not a full historical',
    'reconstruction. No stock, exact factory position or conversion probability is inferred.', '',
    'FINAL TEST RESULTS',
    'Backend: 417 passed (388 baseline plus 29 new lead cases).',
    'Existing API integration: 42 passed. Territory HTTP: 10 passed. Lead HTTP: 10 passed.',
    'Complete existing Chromium: 69 passed. Territory/geography: 14 passed.',
    'New Lead Discovery Chromium: 11 passed. Enhanced dataset tooling: 12 passed.',
    'ESLint, strict TypeScript production build and generated lead contract --check passed.',
    'All final command exit codes are zero. Remaining failures: none.',
    'Initial failures were investigated, not removed: a new fixture violated existing',
    'line arithmetic; a new test used the wrong retry label; React compiler rejected',
    'initial manual memoization. These were corrected. Contended/incomplete browser',
    'and capture runs and one old context-teardown timeout were superseded by complete',
    'serial runs without weakening unrelated assertions. Historical logs are retained.',
    'Existing TestClient/httpx deprecation and dependency module-directive warnings remain.', '',
    'PERFORMANCE AND PRESERVATION',
    f"Actual sequential HTTP requests: {len(http['requests'])}, all status 200. " + http['transport'],
    json.dumps(http['summary']),
    'These local samples include response transfer/JSON and are not throughput guarantees.',
]
for name, value in databases.items(): report.append(name+' SHA-256 unchanged: '+value['after_sha256'])
report += [
    'Both integrity checks: ok. Foreign-key violations: zero. Schema version: 3.',
    'Original/enhanced schema definitions are identical. All 31 protected originals',
    'and all unrelated incoming working files remain byte-identical. The staged diff',
    'is unchanged. The existing API suite generated an old Phase 3B artifact; its exact',
    'incoming bytes were restored. Only five existing implementation/test files changed:',
    *sorted(changes), '',
    'The incoming enhanced dataset/reference selection is restored on port 8000,',
    'with ordinary frontend 5173 running. Owned 8002/8003/5174 verification services',
    'are stopped. Permanent .env/defaults, both databases, engine and migrations are unchanged.', '',
    'LOCAL STARTUP — POWERSHELL FROM REPOSITORY ROOT',
    'The restored application is available at http://localhost:5173/leads .',
    'For a fresh backend after stopping the intended old development process:',
    "  $env:NEXTRACE_DATABASE_PATH = (Resolve-Path .\\data\\nextrace_demo.sqlite).Path",
    "  $env:NEXTRACE_REFERENCE_TIME = '2026-11-28T00:00:00+00:00'",
    '  .\\.venv\\Scripts\\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000',
    'In another terminal: cd frontend; npm run dev',
    'A separate enhanced demo uses backend 8002 and frontend/scripts/preview-enhanced.mjs',
    'on 5174 with VITE_API_BASE_URL=http://127.0.0.1:8002/api and matching CORS origins.',
    'Only the existing geographic demo needs explicit NEXTRACE_LOCAL_MAP=1 rights opt-in;',
    'Lead Discovery itself needs no national geometry.', '',
    'For fixture-specific existing API/browser checks, temporarily use original',
    'data/nextrace.sqlite on 8000 with no reference override (current UTC). New enhanced',
    'Lead/territory tests use 8002/5174; original comparison HTTP uses original 8003.',
    'Do not change permanent defaults or substitute demo values into fixture assertions.', '',
    'COMMANDS EXECUTED', *[r['command'] for r in runs], '',
    'ARTIFACTS',
    'docs/LEAD_DISCOVERY_API.md; docs/LEAD_DISCOVERY_SCHEMAS.json;',
    'docs/LEAD_DISCOVERY_HTTP_EXAMPLES.json; docs/PHASE_4_BASELINE_OPENAPI.json;',
    'docs/PHASE_5_HTTP_VERIFICATION.json; docs/PHASE_5_VERIFICATION.json;',
    'docs/PHASE_5_PRESERVATION.json; docs/phase5-screenshots/01-lead-discovery-workspace.png;',
    'docs/phase5-screenshots/02-supplier-product-results.png;',
    'docs/phase5-screenshots/03-selected-lead-reasons.png;',
    'docs/phase5-screenshots/04-scoped-evidence-inspection.png.',
    'All four are actual enhanced-data browser captures and were visually reviewed.',
    'Logs/baseline/initial failures: backend/.pytest_cache/phase5 (local ignored QA state).', '',
    'READINESS AND LIMITS',
    'The read-only supplier-catalogue workflow is ready as the Phase 6 foundation.',
    'Full Next-Need and Pathfinder workflows remain unfinished placeholders. No Phase 6',
    'implementation began. Catalogue/history limits, inferred technical compatibility,',
    'full-request stored score scope, data/work budgets, no authentication/deployment,',
    'and existing map redistribution restrictions remain explicit.',
]
(ROOT/'PHASE_5_REPORT.txt').write_text('\n'.join(report)+'\n', encoding='utf8')
print(json.dumps({'databases_identical': True, 'protected_files_unchanged': 31, 'index_unchanged': True,
                  'old_paths_unchanged': 27, 'old_schemas_unchanged': 157, 'modified_existing_files': sorted(changes),
                  'new_files': len(created), 'remaining_failures': []}, indent=2))
