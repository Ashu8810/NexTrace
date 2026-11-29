"""Verify the captured Phase 6 baseline and actual completed runs, then write reports.

No staging, commits, data writes, test edits or service mutations. Requires local QA logs.
"""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import socket
import sqlite3
import subprocess
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT/'backend/.pytest_cache/phase6'
BASELINE = json.loads((CACHE/'baseline.json').read_text(encoding='utf8'))


def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def git(*args): return subprocess.check_output(['git', *args], cwd=ROOT)
def write(name, body): (ROOT/name).write_text(json.dumps(body, indent=2)+'\n', encoding='utf8')


artifact = 'docs/PHASE_3B_LIVE_TRAJECTORY.json'
backup = CACHE/'copies/PHASE_3B_LIVE_TRAJECTORY.json'
assert sha(backup)==BASELINE['files'][artifact]
if sha(ROOT/artifact)!=sha(backup): (ROOT/artifact).write_bytes(backup.read_bytes())
assert git('rev-parse', 'HEAD').decode().strip()==BASELINE['head']
index = hashlib.sha256(git('diff', '--cached', '--binary')).hexdigest()
assert index==BASELINE['index_sha256']
protected = {p: {'before': h, 'after': sha(ROOT/p)} for p,h in BASELINE['protected'].items()}
assert len(protected)==31 and all(v['before']==v['after'] for v in protected.values())
databases = {}; schemas = []
for name, before in BASELINE['databases'].items():
    assert sha(ROOT/name)==before
    with sqlite3.connect((ROOT/name).resolve().as_uri()+'?mode=ro', uri=True) as db:
        db.execute('PRAGMA query_only=ON')
        integrity = [r[0] for r in db.execute('PRAGMA integrity_check')]
        fk = list(db.execute('PRAGMA foreign_key_check'))
        version = db.execute('PRAGMA user_version').fetchone()[0]
        schema = list(db.execute('SELECT type,name,tbl_name,sql FROM sqlite_master WHERE sql IS NOT NULL ORDER BY type,name'))
        tables = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
        counts = {t: db.execute('SELECT COUNT(*) FROM "'+t.replace('"','""')+'"').fetchone()[0] for t in tables}
    assert integrity==['ok'] and not fk and version==3 and sha(ROOT/name)==before
    schemas.append(schema)
    databases[name] = {'before_sha256': before, 'after_sha256': sha(ROOT/name), 'byte_identical': True,
        'integrity': integrity, 'foreign_key_violations': fk, 'user_version': version,
        'schema_sha256': hashlib.sha256(json.dumps(schema).encode()).hexdigest(), 'table_counts': counts}
assert schemas[0]==schemas[1]
allowed = {'backend/app/main.py', 'backend/tests/test_api.py', 'frontend/src/App.tsx',
    'frontend/src/components/AppShell.tsx', 'frontend/tests/browser/workspace.spec.ts',
    'frontend/src/components/account/BriefSection.tsx', 'frontend/src/components/account/OpportunitiesSection.tsx',
    'frontend/src/components/trajectory/OpportunityEvolutionSection.tsx',
    'frontend/src/pages/LeadDiscoveryPage.tsx', 'frontend/src/pages/TerritoryPage.tsx'}
changes = {p: {'before': h, 'after': sha(ROOT/p)} for p,h in BASELINE['files'].items() if sha(ROOT/p)!=h}
assert set(changes)==allowed, f'Unexpected existing changes: {set(changes)^allowed}'
with urlopen('http://127.0.0.1:8000/openapi.json', timeout=30) as response: current = json.load(response)
assert len(current['paths'])==35
for path, definition in BASELINE['openapi']['paths'].items(): assert current['paths'][path]==definition, path
for name, definition in BASELINE['openapi']['components']['schemas'].items(): assert current['components']['schemas'][name]==definition, name
assert len(BASELINE['openapi']['paths'])==31 and len(BASELINE['openapi']['components']['schemas'])==170
exported = json.loads((ROOT/'docs/NEXT_NEED_INTELLIGENCE_SCHEMAS.json').read_text(encoding='utf8'))
for path, definition in exported['paths'].items(): assert current['paths'][path]==definition
for name, definition in exported['components']['schemas'].items(): assert current['components']['schemas'][name]==definition
restricted = [str(p.relative_to(ROOT)).replace('\\','/') for folder in ['data/geography/restricted-soi', 'docs/phase4-screenshots'] for p in (ROOT/folder).rglob('*') if p.is_file()]
tracked = git('ls-files','--','data/geography/restricted-soi','docs/phase4-screenshots').decode().splitlines()
staged = git('diff','--cached','--name-only','--','data/geography/restricted-soi','docs/phase4-screenshots').decode().splitlines()
assert not tracked and not staged
for name in restricted: assert subprocess.run(['git','check-ignore','-q',name], cwd=ROOT).returncode==0
ports = {}
for port in [8000,5173,8002,8003,5174]:
    try:
        with socket.create_connection(('localhost',port), timeout=.3): ports[str(port)]=True
    except OSError: ports[str(port)]=False
assert ports=={'8000':True,'5173':True,'8002':False,'8003':False,'5174':False}
with urlopen('http://127.0.0.1:8000/api/territories/overview', timeout=30) as response: restored=json.load(response)
with urlopen('http://127.0.0.1:8000/api/territories/metadata', timeout=30) as response: restored_metadata=json.load(response)
assert restored['metrics']['company_count']==110 and restored['as_of']=='2026-11-28T00:00:00Z'
assert restored['reference_mode']=='configured' and not restored_metadata['map_asset']['available']
checks = [
    ('backend','453 passed','python -m pytest backend/tests -q'),
    ('existing-api','pass 42','npm run test:api'),
    ('territory-api','pass 10','node --test scripts/territory.integration.mjs'),
    ('leads-api','pass 10','node --test scripts/leads.integration.mjs'),
    ('next-needs-api','pass 10','node --test scripts/next-needs.integration.mjs'),
    ('tooling','12 passed','python -m pytest enhancement/tests -q'),
    ('existing-browser','69 passed','npx playwright test'),
    ('territory-browser','14 passed','npx playwright test --config playwright.territory.config.ts'),
    ('leads-browser','11 passed','npx playwright test --config playwright.leads.config.ts'),
    ('next-needs-browser','14 passed','npx playwright test --config playwright.next-needs.config.ts'),
    ('lint','eslint .','npm run lint'),('build','built in','npm run build'),
    ('types','','node scripts/generate-next-need-types.mjs --check'),
    ('capture','Captured five actual','node scripts/capture-phase6.mjs'),
    ('http','Company','python backend/scripts/verify_phase6_http.py')]
runs = []
for name, token, command in checks:
    log=CACHE/(name+'.log'); result=json.loads((CACHE/(name+'.result.json')).read_text(encoding='utf-8-sig'))
    content=log.read_text(encoding='utf8', errors='replace')
    assert result['exit_code']==0 and token in content, 'Unresolved verification: '+name
    runs.append({'command':command,'exit_code':0,'log':str(log.relative_to(ROOT)).replace('\\','/'),
        'log_sha256':sha(log),'tail':content.splitlines()[-10:]})
http=json.loads((ROOT/'docs/PHASE_6_HTTP_VERIFICATION.json').read_text(encoding='utf8'))
assert all(r['status']==200 for r in http['requests'])
captures=json.loads((ROOT/'docs/phase6-screenshots/capture-results.json').read_text(encoding='utf8'))
assert captures['screenshots']==5 and not captures['errors'] and not captures['restricted_geometry_included']
assert len(list((ROOT/'docs/phase6-screenshots').glob('*.png')))==5
created=set(p for p in git('ls-files','--cached','--others','--exclude-standard','-z').decode().split('\0') if p)-BASELINE['files'].keys()
created.update({'PHASE_6_REPORT.txt','docs/PHASE_6_PRESERVATION.json','docs/PHASE_6_VERIFICATION.json'})
preservation={'captured_at':datetime.now(timezone.utc).isoformat(),'baseline_captured_at':BASELINE['captured_at'],
    'baseline_head':BASELINE['head'],'baseline_contract_test':'1 passed before implementation',
    'databases':databases,'protected_file_count':31,'protected_files':protected,'all_protected_byte_identical':True,
    'preexisting_files_checked':len(BASELINE['files']),'intentional_existing_changes':changes,
    'all_other_existing_staged_and_unstaged_work_preserved':True,
    'git_index':{'before_sha256':BASELINE['index_sha256'],'after_sha256':index,'unchanged':True},
    'restored_old_generated_artifact':artifact,'old_openapi_paths_identical':31,'old_openapi_schemas_identical':170,
    'total_paths':len(current['paths']),'total_schemas':len(current['components']['schemas']),
    'new_paths':sorted(set(current['paths'])-BASELINE['openapi']['paths'].keys()),'new_files':sorted(created),
    'restricted_files_checked':restricted,'restricted_tracked':tracked,'restricted_staged':staged,
    'restricted_source_display_and_phase4_screenshots_ignored':True,
    'service_ports_after_cleanup':ports,'restored_port8000_dataset':'data/nextrace_demo.sqlite',
    'restored_port8000_reference':restored['as_of'],'restored_map_available':restored_metadata['map_asset']['available'],
    'permanent_defaults_changed':False,
    'engine_or_migrations_changed':False,'git_stage_commit_or_push_performed':False}
verification={'captured_at':datetime.now(timezone.utc).isoformat(),'runs':runs,
    'final_pass_counts':{'backend':453,'existing_api':42,'territory_http':10,'leads_http':10,'next_needs_http':10,
        'existing_chromium':69,'territory_chromium':14,'leads_chromium':11,'next_needs_chromium':14,'dataset_tooling':12},
    'remaining_failures':[],'live_http':http['summary'],'live_http_requests':len(http['requests']),
    'legacy_score_audit':http['legacy_score_audit'],
    'screenshots':[{'path':str(p.relative_to(ROOT)).replace('\\','/'),'sha256':sha(p)} for p in sorted((ROOT/'docs/phase6-screenshots').glob('*.png'))],
    'visual_review':'All five actual enhanced-data browser captures visually reviewed. No restricted map geometry is included.',
    'superseded_browser_runs':[{'suite':name,'exit_code':1,
        'log':str((CACHE/(name+'-initial.log')).relative_to(ROOT)).replace('\\','/'),
        'log_sha256':sha(CACHE/(name+'-initial.log'))} for name in ['territory-browser','leads-browser']],
    'initial_failures_and_resolution':[
        'New event-cutoff fixture violated ended_at >= started_at; corrected both future timestamps while retaining the session/event cutoff test.',
        'Rejected requirement matches disappeared from selected detail; query now retains focal matched versions, while eligibility still follows the original rejection policy.',
        'New controlled checkbox test raced React Router state and looked inside a remounted closed picker; it now verifies checked state after clicking and opens the actual picker after supplier changes.',
        'Client URL validation could throw before producing a promise; async wrappers now let the existing hook render invalid-link errors.',
        'Added explicit retained-peer-contribution privacy and revision byte-budget regression cases; both pass without changing the original engine.',
        'The first final enhanced browser matrix had one Territory regional-data loading timeout (13 passed) and one Lead default-supplier loading timeout (10 passed). Both complete suites were rerun serially with original assertions/timeouts unchanged; final results are recorded separately.'
    ],'preservation_manifest':'docs/PHASE_6_PRESERVATION.json'}
write('docs/PHASE_6_PRESERVATION.json',preservation); write('docs/PHASE_6_VERIFICATION.json',verification)
report=[
    'NexTrace — Phase 6: Complete Next-Need Intelligence',
    'Implementation and final verification — 29 November 2026 (Asia/Calcutta)','',
    'DELIVERED',
    'Complete read-only backend/frontend product investigation at /next-need. Search',
    'existing companies; optionally select a catalogue supplier and searchable product/',
    'category union; pin UTC reference; inspect supported opportunities, observations,',
    'requirements, original scores/revisions, actions and scoped evidence. Loading,',
    'retry, empty, unavailable, mobile and stale-response cancellation states are covered.',
    'Account brief/opportunities, Lead details, Trajectory Future and Territory account',
    'rows preserve representable company/reference/catalogue context. Broader links',
    'are labelled. Pathfinder remains planned; no Phase 7 implementation is included.','',
    'ADDITIVE GET API', *sorted(set(current['paths'])-BASELINE['openapi']['paths'].keys()),
    'All 31 previous path definitions and all 170 previous schema definitions remain',
    'identical. Exact inventory is 35 paths; original 20/138 and Phase 4 27/157 contract',
    'checks remain. New contracts use Pydantic allowlists and generated TypeScript.','',
    'INTELLIGENCE AND REUSE',
    'Unique-product metrics overlap across completed history, engagement, applicable',
    'requirements, independently supported gaps and retained inference. Absence alone',
    'never establishes relevance. Unknown sellers prevent gap claims. Supplier choice',
    'restricts current catalogue only; historical sellers remain independent. Without',
    'a supplier, observed buyer completions include unknown sellers with separate',
    'attribution labels. With a supplier, quantities/value/intervals use that seller.',
    'Paid/fulfilled trusted links, exact matching-line paise strings, separate currency',
    'totals and descriptive intervals are preserved. No expected reorder date exists.',
    'Actual event types/times respect both session and event cutoff. Browsing is not',
    'demand or supplier attribution. Original freshness/lifecycle/requirement versions',
    'and endpoint-specific rejection rules establish eligibility; ineligible context',
    'remains inspectable. Category matches require technical confirmation.','',
    'Inspected analytics.product_gaps(s, company_id, as_of): read-only, exact retained',
    'header-cutoff/global purchase semantics and unrestricted contribution evidence.',
    'Inspected pathfinder.next_need_for_business(s, company_id, requesting_business_id,',
    'as_of, policy=None): read-only live heuristic, per-product queries, different session',
    'cutoff/repeat-date semantics. Neither is presented as a retained score or invoked',
    'to generate a second numerical recommendation. Original mutation/evaluation,',
    'refresh, requirement synchronization and graph/snapshot writers are never called.',
    'Reused TerritoryData trusted bulk attribution, original signal_state policy,',
    'AccountContext and trajectory snapshot/components/reasons/state/action helpers.',
    'No protected engine, data, schema, migrations, dependencies or thresholds changed.','',
    'Retained score/category/confidence/components/reasons/actions are unchanged and',
    'explicitly legacy supplier-unattributed even inside a supplier catalogue. Latest',
    'applicable snapshots use evaluation cutoff then recording time and ID. Headers,',
    'generation and recording times remain separate. Future cutoffs are context, not',
    'forecasts; later recordings are labelled or explicitly filtered. Missing historical',
    'product identity remains unavailable. Inactive inference does not establish support.',
    'All enhanced revisions lack retained method identity: no equivalent-method delta,',
    'trend interpolation, probability or confidence aggregation is invented.',
    'Preferred stored actions retain their snapshot scope; fallback review suggestions',
    'are labelled evidence-based investigation rules, never outreach or commitments.',
    'Original fixed weights and identity multiplication do not renormalize sparse or',
    'decayed factors. Low scores remain low and do not gate strong direct evidence.',
    'Protected formula: round(100 * identity_confidence * (0.15*history + 0.25*browsing',
    '+ 0.15*external + 0.15*peers + 0.30*project), 2). Retained confidence is the original',
    'identity-weighted maximum component. This endpoint does not rerun either formula.',
    'Legacy score audit: '+json.dumps(http['legacy_score_audit']),
    'Peer logic uses same-industry/high-value customers and does not prove technical',
    'need. Its global purchase-value midpoint is not partitioned by currency. Only',
    'its retained component is exposed; peer identity/count/private history',
    'is unavailable. Every offered reference intersects account/reference allowlists',
    'and focal owned entities or selected public product. Contribution links alone do',
    'not expose another buyer. Native Evidence Inspector redaction/provenance is reused.','',
    'ACTUAL ENHANCED DEMONSTRATION — 2026-11-28T00:00:00Z']
for row in http['demonstrations']:
    report.append('Company '+row['company_id']+' — '+row['company']+': '+json.dumps(row['metrics']))
    for p in row['sample_products']:
        report.append(f"  Product {p['id']} {p['name']}: {', '.join(p['classifications'])}; completed {p['purchases']['completed_order_count']}, events {p['engagement']['event_count']}, eligible matches {p['applicable_requirements']}, revisions {p['revision_count']}, original score/category {p['score']}/{p['category']}; signal statuses {','.join(s['effective_status'] for s in p['signals']) or 'none'}.")
report += [
    'Supplier catalogue checks: '+json.dumps(http['supplier_catalogues']),
    'Actual examples include historical 2020 cutoff, later-recording exclusion, Sensors',
    'and product filtering, unsupported all-products review, missing methods/scores and',
    'original-database responses. No scenario was fabricated to force a recommendation.','',
    'FINAL VERIFICATION',
    'Backend: 453 passed (417 existing plus 36 new cases). Existing API: 42 passed.',
    'Territory HTTP: 10. Lead HTTP: 10. Next-Need HTTP: 10. All passed.',
    'Chromium: existing 69; territory/geography 14; leads 11; Next-Need 14. All passed.',
    'Enhanced tooling: 12 passed. ESLint, strict TypeScript/production build and',
    'generated Next-Need type --check passed. Focused tests preceded one complete final',
    'regression matrix; browser suites ran serially. Initial Territory (13 passed/1',
    'loading timeout) and Lead (10 passed/1 loading timeout) runs were superseded by',
    'complete unchanged serial reruns. All final command exit codes are zero.',
    'Remaining failures: none. Initial fixture, detail-query, asynchronous validation',
    'and picker locator failures are documented in the verification manifest and fixed',
    'without weakening unrelated assertions. Existing httpx TestClient deprecation and',
    'dependency module-directive warnings remain. No dependency change was introduced.','',
    'PERFORMANCE AND WORK LIMITS',
    f"Actual sequential HTTP samples: {len(http['requests'])}, all 200. "+http['transport'],
    json.dumps(http['summary']),
    'Summary retrieval is bulk and does not construct account graphs. Selected evidence',
    'is loaded on demand. Inherited Territory budgets plus 200 effective products,',
    '5,000 focal headers/actions, 20,000 revisions, 64,000 bytes per revision and',
    '2,000,000 revision payload bytes per account are enforced. Detail additionally',
    'guards evidence/graph/identity/requirement tables and bounds result previews.',
    'Exceeding work budgets is explicit 503 rather than silently partial intelligence.','',
    'PRESERVATION']
for name,value in databases.items(): report.append(name+' SHA-256 unchanged: '+value['after_sha256'])
report += [
    'Both integrity checks: ok; foreign-key violations: zero; schema version: 3.',
    'Original/enhanced schema definitions are identical. All 31 protected files and all',
    f"unrelated incoming files among {len(BASELINE['files'])} captured files remain byte-identical.",
    'Git HEAD and staged diff remain unchanged. The old generated Phase 3B API artifact',
    'was restored byte-for-byte after its existing suite ran. No stage/commit/push.',
    'Restricted SOI source/display geometry and local Phase 4 map captures remain',
    'ignored, untracked and unstaged. The five new screenshots contain no map geometry.',
    'Incoming enhanced dataset/reference restored on 8000; user frontend 5173 retained.',
    'Owned verification ports 8002/8003/5174 stopped. Permanent .env/defaults unchanged.','',
    'EXACT MODIFIED EXISTING FILES',*sorted(changes),'','EXACT NEW FILES',*sorted(created),'',
    'LOCAL STARTUP — POWERSHELL FROM REPOSITORY ROOT',
    'Restored feature: http://localhost:5173/next-need',
    'For fresh startup after stopping only the intended old backend:',
    "  $env:NEXTRACE_DATABASE_PATH = (Resolve-Path .\\data\\nextrace_demo.sqlite).Path",
    "  $env:NEXTRACE_REFERENCE_TIME = '2026-11-28T00:00:00Z'",
    '  .\\.venv\\Scripts\\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000',
    'In another terminal: cd frontend; npm run dev',
    'Original regression fixture: data/nextrace.sqlite, 8000, reference override unset.',
    'Enhanced verification: 8002, pinned reference, CORS http://127.0.0.1:5174 and',
    'http://localhost:5174; frontend VITE_API_BASE_URL=http://127.0.0.1:8002/api with',
    'node scripts/preview-enhanced.mjs on 5174. Original comparison HTTP: 8003.',
    'Only territory map tests use explicit existing NEXTRACE_LOCAL_MAP=1 opt-in.',
    'Next-Need itself needs no map source asset. See API documentation for commands.','',
    'COMMANDS EXECUTED',*[r['command'] for r in runs],'',
    'ARTIFACTS AND READINESS',
    'docs/NEXT_NEED_INTELLIGENCE_API.md; generated schemas/types; actual HTTP examples;',
    'docs/PHASE_6_HTTP_VERIFICATION.json; verification/preservation manifests;',
    'docs/PHASE_5_BASELINE_OPENAPI.json; five visually reviewed actual screenshots in',
    'docs/phase6-screenshots. Local ignored logs/baseline: backend/.pytest_cache/phase6.',
    'Read-only Next-Need is ready as the Phase 7 foundation. Complete Opportunity',
    'Pathfinder remains unfinished. Latest-known historical context, unknown method',
    'identity/peer detail, inferred technical fit, work budgets and geographic license',
    'restrictions remain explicit. No authentication, deployment, forecast, new scoring',
    'algorithm, ingestion or Phase 7 implementation was added.']
(ROOT/'PHASE_6_REPORT.txt').write_text('\n'.join(report)+'\n',encoding='utf8')
status=git('status','--short','--untracked-files=all').decode()
(CACHE/'final-git-status.txt').write_text(status,encoding='utf8')
print(json.dumps({'databases_identical':True,'protected_files_unchanged':31,'index_unchanged':True,
    'old_paths_unchanged':31,'old_schemas_unchanged':170,'modified_existing_files':sorted(changes),
    'new_files':len(created),'remaining_failures':[]},indent=2))
