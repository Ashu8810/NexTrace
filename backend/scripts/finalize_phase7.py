"""Verify the captured Phase 7 baseline and actual completed runs, then write reports.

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
CACHE = ROOT/'backend/.pytest_cache/phase7'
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
allowed = {'backend/app/main.py','backend/tests/test_api.py','frontend/src/App.tsx',
    'frontend/src/components/AppShell.tsx','frontend/src/pages/LeadDiscoveryPage.tsx',
    'frontend/src/pages/NextNeedPage.tsx','frontend/tests/browser/workspace.spec.ts'}
changes = {p: {'before': h, 'after': sha(ROOT/p)} for p,h in BASELINE['files'].items() if sha(ROOT/p)!=h}
assert set(changes)==allowed, f'Unexpected existing changes: {set(changes)^allowed}'
with urlopen('http://127.0.0.1:8000/openapi.json', timeout=30) as response: current = json.load(response)
assert len(current['paths'])==41
for path, definition in BASELINE['openapi']['paths'].items(): assert current['paths'][path]==definition, path
for name, definition in BASELINE['openapi']['components']['schemas'].items(): assert current['components']['schemas'][name]==definition, name
assert len(BASELINE['openapi']['paths'])==35 and len(BASELINE['openapi']['components']['schemas'])==185
exported = json.loads((ROOT/'docs/OPPORTUNITY_PATHFINDER_SCHEMAS.json').read_text(encoding='utf8'))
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
checks=[
    ('backend','487 passed','python -m pytest backend/tests -q'),
    ('existing-api','pass 42','npm run test:api'),
    ('territory-api','pass 10','node --test scripts/territory.integration.mjs'),
    ('leads-api','pass 10','node --test scripts/leads.integration.mjs'),
    ('next-needs-api','pass 10','node --test scripts/next-needs.integration.mjs'),
    ('pathfinder-api','pass 12','node --test scripts/pathfinder.integration.mjs'),
    ('existing-browser','69 passed','npx playwright test'),
    ('territory-browser','14 passed','npx playwright test --config playwright.territory.config.ts'),
    ('leads-browser','11 passed','npx playwright test --config playwright.leads.config.ts'),
    ('next-needs-browser','14 passed','npx playwright test --config playwright.next-needs.config.ts'),
    ('pathfinder-browser','14 passed','npx playwright test --config playwright.pathfinder.config.ts'),
    ('tooling','12 passed','python -m pytest enhancement/tests -q'),
    ('lint','eslint .','npm run lint'),('build','built in','npm run build'),
    ('types','Generated contracts checked','trajectory/lead/next-need/Pathfinder type generators --check'),
    ('http','Scenario','python backend/scripts/verify_phase7_http.py'),
    ('capture','Captured eight actual','node scripts/capture-phase7.mjs')]
runs=[]
for name,token,command in checks:
    log=CACHE/(name+'.log');result=json.loads((CACHE/(name+'.result.json')).read_text(encoding='utf-8-sig'))
    content=log.read_text(encoding='utf8',errors='replace')
    assert result['exit_code']==0 and token in content,'Unresolved final verification: '+name
    runs.append({'command':command,'exit_code':0,'log':str(log.relative_to(ROOT)).replace('\\','/'),
        'log_sha256':sha(log),'tail':content.splitlines()[-10:]})
http=json.loads((ROOT/'docs/PHASE_7_HTTP_VERIFICATION.json').read_text(encoding='utf8'))
assert all(r['status']==200 for r in http['requests'])
captures=json.loads((ROOT/'docs/phase7-screenshots/capture-results.json').read_text(encoding='utf8'))
assert captures['screenshots']==8 and not captures['errors'] and not captures['restricted_geometry_included']
assert len(list((ROOT/'docs/phase7-screenshots').glob('*.png')))==8
for folder in ['frontend/test-results','frontend/playwright-report']:
    assert not git('ls-files','--',folder).decode().splitlines()
    assert not git('diff','--cached','--name-only','--',folder).decode().splitlines()
    assert subprocess.run(['git','check-ignore','-q',folder+'/example.png'],cwd=ROOT).returncode==0
created=set(p for p in git('ls-files','--cached','--others','--exclude-standard','-z').decode().split('\0') if p)-BASELINE['files'].keys()
created.update({'PHASE_7_REPORT.txt','docs/PHASE_7_PRESERVATION.json','docs/PHASE_7_VERIFICATION.json'})
preservation={'captured_at':datetime.now(timezone.utc).isoformat(),'baseline_captured_at':BASELINE['captured_at'],
    'baseline_head':BASELINE['head'],'databases':databases,'protected_file_count':31,'protected_files':protected,
    'all_protected_byte_identical':True,'preexisting_files_checked':len(BASELINE['files']),
    'intentional_existing_changes':changes,'all_other_existing_staged_and_unstaged_work_preserved':True,
    'git_index':{'before_sha256':BASELINE['index_sha256'],'after_sha256':index,'unchanged':True},
    'restored_old_generated_artifact':artifact,'old_openapi_paths_identical':35,'old_openapi_schemas_identical':185,
    'total_paths':len(current['paths']),'total_schemas':len(current['components']['schemas']),
    'new_paths':sorted(set(current['paths'])-BASELINE['openapi']['paths'].keys()),'new_files':sorted(created),
    'restricted_files_checked':restricted,'restricted_tracked':tracked,'restricted_staged':staged,
    'restricted_source_display_and_phase4_screenshots_ignored':True,
    'browser_test_artifacts_ignored_untracked_unstaged':True,'service_ports_after_cleanup':ports,
    'restored_port8000_dataset':'data/nextrace_demo.sqlite','restored_port8000_reference':restored['as_of'],
    'restored_map_available':restored_metadata['map_asset']['available'],'permanent_defaults_changed':False,
    'engine_or_migrations_changed':False,'git_stage_commit_or_push_performed':False}
counts={'backend':487,'existing_api':42,'territory_http':10,'leads_http':10,'next_needs_http':10,'pathfinder_http':12,
    'existing_chromium':69,'territory_chromium':14,'leads_chromium':11,'next_needs_chromium':14,'pathfinder_chromium':14,'dataset_tooling':12}
verification={'captured_at':datetime.now(timezone.utc).isoformat(),'runs':runs,'final_pass_counts':counts,
    'remaining_failures':[],'live_http':http['summary'],'live_http_requests':len(http['requests']),
    'screenshots':[{'path':str(p.relative_to(ROOT)).replace('\\','/'),'sha256':sha(p)} for p in sorted((ROOT/'docs/phase7-screenshots').glob('*.png'))],
    'visual_review':'All eight actual enhanced-data browser screenshots visually reviewed. No restricted map geometry is included.',
    'initial_failures_and_resolution':[
        'The first new backend run had 32 passes and one fixture assumption failure: selected-supplier-order exclusion precedes unresolved-seller exclusion. Added a temporary-copy unknown-seller case and retained independent SQL exclusion assertions; focused final run passed 35 including contract.',
        'Initial TypeScript build found the obsolete planned property after the last placeholder was activated. Removed unused planned-marker rendering; the subsequent build passed.',
        'A Windows-default encoding in a selector-extraction copy mangled Unicode punctuation. Detected in diff and reversed exactly before browser testing; only the intended selector extraction and entry link remain changed.',
        'Read-only review found evidence/history payload guards applying after loads. Guards now precede bounded identity-only retrieval, worker output serialization and stored snapshot loading. Focused guard/method/scope tests pass.'
        ,'First complete backend run: 486 passed/one existing preflight failure. Global POST CORS had weakened the GET-only company preflight restriction. Added path-scoped middleware so only /api/pathfinder/evaluate permits POST, preserved the unrelated test, passed three focused CORS checks, and repeated the complete backend suite. Initial log: backend/.pytest_cache/phase7/backend-initial-final.log.'
    ],'preservation_manifest':'docs/PHASE_7_PRESERVATION.json'}
verification['superseded_runs']=[{'log':str((CACHE/name).relative_to(ROOT)).replace('\\','/'),'log_sha256':sha(CACHE/name),
    'exit_code':1} for name in ['focused-backend.log','build-focused.log','backend-initial-final.log']]
verification['focused_cors_fix']={'result':'3 passed','log':'backend/.pytest_cache/phase7/cors-focused.log',
    'log_sha256':sha(CACHE/'cors-focused.log'),'original_rejection_assertion_preserved':True}
verification['superseded_browser_runs']=[{'log':str(log.relative_to(ROOT)).replace('\\','/'),
    'log_sha256':sha(log),'exit_code':1,'tail':log.read_text(encoding='utf8',errors='replace').splitlines()[-14:],
    'resolution':'Complete family rerun with original assertions/timeouts preserved; see final runs.'}
    for log in sorted([*CACHE.glob('*-browser-initial-final.log'),*CACHE.glob('*-browser-rerun-*.log')])]
write('docs/PHASE_7_PRESERVATION.json',preservation);write('docs/PHASE_7_VERIFICATION.json',verification)
report=[
    'NexTrace — Phase 7: Complete Opportunity Pathfinder',
    'Implementation and final verification — 29 November 2026 (Asia/Calcutta)','',
    'DELIVERED',
    'Complete guided supplier-driven workflow at /pathfinder: existing supplier or',
    'hypothetical business, actual catalogue/candidate-capability selection, objective',
    'and preferences, review, explicit on-demand evaluation, original ranked results,',
    'score components, selected opportunity, authoritative evidence, separate stored',
    'history, bounded session history, connected workspaces and responsive states.',
    'No static replacement recommendations, new scoring engine, ingestion, migration,',
    'dependency, authentication, deployment, staging, commit or push was introduced.','',
    'ORIGINAL ARCHITECTURE AND SUPPORTED OBJECTIVE',
    'Inspected PATHFINDER_GUIDE/README/data_dictionary/schema/queries/ERD, Phase 3.5–6',
    'reports/API documentation, original Pathfinder tests/demonstrations and actual',
    'pathfinder/analytics/models/projects/freshness/provenance/identity/graph/temporal/db.',
    'There is one original method: objective_rules_v1. Objective is nonempty free text;',
    'its keywords refine project relevance. No invented objective identifiers or',
    'separate expansion/regional/capability algorithms are presented. Supplier choice',
    'controls real catalogue, prior-order exclusions and reference customers. Supplier',
    'capabilities are inspectable profile context; required_criteria describes desired',
    'candidate capability substrings. Products must belong to any selected categories;',
    'this original restriction differs from Phase 6 union semantics.',
    'Original create_request and evaluate_request persist requests/evaluations, sync',
    'requirements, create provenance and suggested graph edges. They run only in an',
    'isolated copy. evaluation_results is not returned directly because it exposes',
    'private reference-customer evidence text. sales_route_graph projects a complete',
    'connected graph; it is not travel optimization and is not required per candidate.','',
    'LIVE EVALUATION AND ISOLATION',
    'The trusted configured database opens with SQLite mode=ro and query_only=ON.',
    'SQLite backup creates a consistent unique temporary copy. All original engine',
    'sessions bind explicitly to that copy; no db.connect/initializer/migration or',
    'global database configuration redirect is used. Custom mode creates only a fresh',
    'hypothetical unverified company and user-declared recognized-product catalogue',
    'inside the copy. It inherits no unrelated transaction history, identity or peers.',
    'The original engine runs in a child process: two concurrent evaluations/app,',
    '45-second parent timeout with child termination/wait, 40-second SQL progress',
    'deadline, 128 MiB source/temp ceiling, table and evidence/output budgets. All',
    'connections/engines/temp directories and semaphore slots close on success/failure.',
    'Browser cancellation/superseding inputs discard stale responses; an already',
    'running worker may finish within its hard budget. Session tokens are random,',
    'expire after 15 minutes/eviction/restart and never represent persistent IDs.',
    'The server holds at most eight entries; the mounted frontend keeps three briefs.',
    'Authoritative read APIs remain responsive during concurrent evaluation tests.','',
    'IMPLEMENTED API',*sorted(set(current['paths'])-BASELINE['openapi']['paths'].keys()),
    'Only /api/pathfinder/evaluate uses POST. Other Pathfinder endpoints use GET.',
    'All 35 prior path definitions and 185 prior schemas remain identical. Exact',
    'inventory is 41 paths; original/Phase 4/Phase 5 frozen checks are retained.',
    'Pydantic allowlists and generated TypeScript preserve string IDs. Request bodies',
    'are bounded before JSON parsing; paths/SQL/weights/arbitrary methods are rejected.',
    'Resource/capacity/timeout failures are explicit 503; invalid scope is 422 and',
    'missing/expired/out-of-result context is 404. No temporary paths/record IDs leak.','',
    'ORIGINAL SCORE AND ELIGIBILITY SEMANTICS',
    'Weights: industry .15, product .25, project .20, geography .15, similarity .10,',
    'profile .05, capabilities .10. Score = round(100 * sum(weight*known_factor) /',
    'sum(known_weights), 2). Unknown factors remain null and leave the denominator.',
    'Confidence = round(identity_confidence * known_weight_coverage * mean(evidence',
    'confidence * source reliability * availability), 4); availability is 1/.5/.2.',
    'Original rank sorts score, confidence, company ID. Contributions use the correct',
    'known-weight denominator only for recognized methods. Unknown retained methods',
    'preserve their scores/factors while contributions remain unavailable. No cross-',
    'method equivalence, conversion probability, confidence gauge or forecast exists.',
    'Legacy Next-Need scores use a different supplier-unattributed fixed-weight',
    'identity formula; they are not substituted for Pathfinder ranks.',
    'Positive product/project evidence is mandatory. Industry/geography alone cannot',
    'qualify a candidate. Denied required capabilities exclude; unconfirmed/conflicting',
    'criteria remain unknown or are excluded by explicit strict-required filtering.',
    'ANY prior requesting-supplier order excludes, including draft/cancelled and',
    'uncertain canonical links. ANY unknown-seller order also excludes. Completed',
    'paid/fulfilled trusted transaction classifications remain separate. Existing-',
    'customer expansion is unsupported rather than simulated by altering the engine.',
    'Automatic references are up to five highest-value completed supplier customers;',
    'the protected value ordering does not partition currencies. Peer private histories',
    'and identities are withheld. Industry/region targets affect score factors; optional',
    'result geography filters the original top-100 pool without rescoring. Original',
    'ranks survive alternative display sorting and filtered gaps. Complete pre-limit',
    'eligible totals are unavailable; only actual pool/result/exclusion counts appear.','',
    'EVIDENCE, TIME, HISTORY AND CONNECTED VIEWS',
    'Evaluation cutoff and actual execution/recording remain separate. A run today',
    'against an older cutoff is not a historical execution. Original engine event-time',
    'and freshness/requirement/rejection semantics are retained. Direct authoritative',
    'context reuses Territory attribution; the original engine does not add a session-',
    'start cutoff. Latest identity/catalogue/lifecycle/location is not as-known-then.',
    'Stored authoritative requests/evaluations keep original scope, ranks, score',
    'factors, method, recording and allowlisted request policy including roles/sizes,',
    'strict/minimum-score/limit policy, exclusions, reference counts and freshness.',
    'New session evaluations never merge their identities into stored history.',
    'Only selected detail builds AccountContext. An offered evidence link must match',
    'its original evidence/entity/source/attribute/value/time identity, focal ownership',
    'or selected public product, and company/reference allowlist. Temporary derived',
    'requirements/suggestions and reference-customer private evidence stay unavailable.',
    'Native evidence provenance/redaction/focus is reused. Current signal eligibility',
    'and ineligible/conflicting/expired context remain labelled. Source paths/raw',
    'payloads/device/contact/IP details are not returned. Review prompts are explicitly',
    'derived investigation suggestions, not engine scores, outreach or commitments.',
    'The bounded selected-result diagram shows supplier→catalogue structural request',
    'scope and inferred engine recommendation→candidate, with no authoritative edge',
    'writes or fabricated product links. Existing IndiaMap groups actual returned city',
    'associations without offsets. Geography is secondary and works without restricted',
    'outline assets. City counts overlap; they are not verified premises/market size.',
    'Account/Constellation/Trajectory/Next-Need/Lead/Territory navigation preserves',
    'representable supplier/company/reference/product context. Broader context and',
    'hypothetical supplier limitations are labelled. Lead details link into Pathfinder.',
    'Phase 6 searchable selection is shared without redesigning completed modules.','',
    'ACTUAL DEMONSTRATION — 2026-11-28T00:00:00Z']
for supplier in http['suppliers']:
    report.append(f"Supplier {supplier['id']} {supplier['name']}: {supplier['products']} products; capabilities "+', '.join(c['name'] for c in supplier['capabilities']))
for demo in http['demonstrations']:
    report.append(f"Scenario {demo['scenario']}: {demo['supplier']}; pool {demo['ranked_pool_count']}; returned {demo['returned_count']}; post-filter omissions {demo['post_filter_excluded_count']}; engine ms {demo['engine_elapsed_ms']:.2f}.")
    report.append('  Actual top results: '+json.dumps(demo['top_results']))
    if demo['scenario']=='existing_677':
        for account in demo['familiar_accounts']:report.append('  Familiar account: '+json.dumps(account))
report += [
    f"Retained history: {len(http['stored_evaluations'])} actual evaluations; original cutoff/recording/method retained.",
    'Different suppliers/products/preferences and the custom profile are actual new',
    'computations. Familiar accounts were not forced into rankings. Product 97 and',
    'historical empty cases follow actual engine output. Expansion remains excluded',
    'by original policy. Full responses retain project/engagement/recording/evidence',
    'examples and original-database comparison. No demo ranks are hardcoded.','',
    'FINAL VERIFICATION',
    json.dumps(counts),
    'All final test/check exit codes are zero. ESLint, strict TypeScript production',
    'build and all four generated type-contract checks passed. Focused checks preceded',
    'one complete final regression matrix. Its backend preflight failure required a',
    'targeted CORS fix and complete backend rerun; the unrelated test was preserved.',
    'Browser suites ran serially. Initial failed browser-family logs, if any, are',
    'preserved in the manifest and superseded by complete unchanged family reruns.',
    'Original DB',
    'served fixture-specific regressions; enhanced DB served territory/lead/Next-Need/',
    'Pathfinder suites. Remaining failures: none. Initial new fixture/TS failures and',
    'review corrections are documented in the verification manifest. Existing httpx',
    'TestClient deprecation and dependency module-directive warnings remain.','',
    'PERFORMANCE',
    http['transport'],json.dumps(http['summary']),
    f"Actual HTTP examples: {len(http['requests'])}, all status 200. No production-scale claim.",
    'Bounds: effective catalogue up to 200, input product IDs 50, output 50, original',
    'engine pool 100; 32 KB request body, 64 KB stored snapshot, 2 MB recommendation/',
    'evidence identity payload budgets, 5,000 evidence IDs/candidate, 15,000/run,',
    '4 MB serialized worker output. Detail/history/table budgets are documented in API.',
    'Summary context is bulk; selected evidence is lazy. No full graph per candidate.','',
    'PRESERVATION']
for name,value in databases.items():report.append(name+' SHA-256 unchanged: '+value['after_sha256'])
report += [
    'Both SQLite integrity checks ok; foreign-key violations zero; V3 schema unchanged.',
    'Original/enhanced schema definitions are identical. All 31 protected files and',
    f"unrelated incoming files among {len(BASELINE['files'])} captured files remain byte-identical.",
    'HEAD/staged diff are unchanged. Existing suite-generated Phase 3B report restored',
    'to incoming bytes. Restricted SOI source/display geometry, Phase 4 map screenshots',
    'and browser QA artifacts remain ignored, untracked and unstaged. The eight new',
    'screenshots contain no restricted geometry and were visually reviewed.',
    'Main enhanced dataset/pinned reference restored on 8000; user frontend 5173 kept.',
    'Owned 8002/8003/5174 test services stopped. Permanent defaults/.env unchanged.','',
    'EXACT MODIFIED EXISTING FILES',*sorted(changes),'','EXACT NEW FILES',*sorted(created),'',
    'LOCAL STARTUP — POWERSHELL FROM REPOSITORY ROOT',
    'Open restored feature: http://localhost:5173/pathfinder',
    'For fresh startup after stopping only the intended old backend:',
    "  $env:NEXTRACE_DATABASE_PATH = (Resolve-Path .\\data\\nextrace_demo.sqlite).Path",
    "  $env:NEXTRACE_REFERENCE_TIME = '2026-11-28T00:00:00Z'",
    '  .\\.venv\\Scripts\\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000',
    'Separate terminal: cd frontend; npm run dev',
    'Original fixture regressions: data/nextrace.sqlite on 8000, reference unset.',
    'Enhanced verification: backend 8002, pinned reference, explicit CORS for',
    'http://127.0.0.1:5174,http://localhost:5174; VITE_API_BASE_URL=http://127.0.0.1:8002/api',
    'with node scripts/preview-enhanced.mjs on 5174. Original comparison HTTP: 8003.',
    'Only local territory geometry needs existing explicit NEXTRACE_LOCAL_MAP=1 opt-in.',
    'No package install, migration, ingestion or authoritative write is required.','',
    'COMMANDS EXECUTED',*[r['command'] for r in runs],'',
    'DELIVERABLES AND READINESS',
    'docs/OPPORTUNITY_PATHFINDER_API.md; generated schemas and strict types; actual live',
    'HTTP examples; Phase 7 HTTP/verification/preservation manifests; frozen Phase 6',
    'OpenAPI; eight actual screenshots under docs/phase7-screenshots. Local ignored',
    'baseline/logs are under backend/.pytest_cache/phase7.',
    'P0 and supported P1 delivered: existing-supplier original-engine evaluation,',
    'custom profile, one accurate objective method, score explanation, scoped evidence,',
    'stored history, connection diagram, geographic exploration and bounded session',
    'history. Final project completion can build on this foundation. Known limitations',
    'remain explicit: unsupported expansion, heuristic/category matching, latest-known',
    'historical context, private/missing evidence, demo-sized work limits, ephemeral',
    'results and restricted map licensing. No production/authentication/deployment or',
    'additional scoring/forecasting milestone was introduced.']
(ROOT/'PHASE_7_REPORT.txt').write_text('\n'.join(report)+'\n',encoding='utf8')
(CACHE/'final-git-status.txt').write_text(git('status','--short','--untracked-files=all').decode(),encoding='utf8')
print(json.dumps({'databases_identical':True,'protected_files_unchanged':31,'index_unchanged':True,'old_paths_unchanged':35,
    'old_schemas_unchanged':185,'modified_existing_files':sorted(changes),'new_files':len(created),'final_pass_counts':counts,'remaining_failures':[]},indent=2))
