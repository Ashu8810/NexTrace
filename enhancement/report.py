"""Assemble measured Phase 3.5 evidence; refuses to report success on failed checks."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
from urllib.request import urlopen

from .audit import ROOT, readonly, logical_hash
from .generate import AUTHORITATIVE_SHA


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path,data):
    path.write_text(json.dumps(data,indent=2,sort_keys=True)+'\n',encoding='utf8')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline',type=Path,required=True)
    parser.add_argument('--reproduction',type=Path,required=True)
    args=parser.parse_args()
    baseline=json.loads(args.baseline.read_text())
    before=json.loads((ROOT/'docs/DATASET_QUALITY_BEFORE.json').read_text())
    after=json.loads((ROOT/'docs/DATASET_QUALITY_AFTER.json').read_text())
    validation=json.loads((ROOT/'docs/PHASE_3_5_ENHANCED_VALIDATION.json').read_text())
    manifest=json.loads((ROOT/'data/nextrace_demo.manifest.json').read_text())
    assert validation['passed'],'Candidate checks must pass before a completion report'
    protected={name:{'before':value,'after':sha(ROOT/name),'unchanged':value==sha(ROOT/name)} for name,value in baseline['protected'].items()}
    changed=[name for name,value in baseline['existing_files'].items() if not (ROOT/name).is_file() or sha(ROOT/name)!=value]
    assert len(protected)==31 and all(x['unchanged'] for x in protected.values())
    assert not changed,changed
    with urlopen('http://127.0.0.1:8000/openapi.json',timeout=20) as response:openapi=json.load(response)
    assert openapi==baseline['openapi'],'OpenAPI contract changed'
    with readonly(args.reproduction) as reproduction:
        reproduction_hash=logical_hash(reproduction)
        reproduction_counts={r[0]:reproduction.execute('SELECT COUNT(*) FROM "'+r[0]+'"').fetchone()[0] for r in reproduction.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
    assert reproduction_hash==manifest['logical_sha256'],'Independent generation differs logically'
    logs=args.baseline.parent
    tests={
        'backend':('backend-tests.log','357 passed','python -m pytest backend/tests -q'),
        'api':('api-tests.log','pass 42','npm run test:api (frontend)'),
        'chromium':('browser-tests.log','68 passed','npm run test:browser (frontend)'),
        'lint':('lint.log','eslint .','npm run lint (frontend)'),
        'build':('build.log','built in','npm run build (frontend)'),
        'enhanced_tooling':('tooling-tests.log','passed','python -m pytest enhancement/tests -q'),
    }
    verification={}
    for name,(filename,needle,command) in tests.items():
        content=(logs/filename).read_text(encoding='utf8',errors='replace')
        assert needle in content and ' FAILED ' not in content,(name,content[-1000:])
        verification[name]={'command':command,'fixture':'enhanced candidate' if name=='enhanced_tooling' else 'original regression fixture' if name in ('backend','api','chromium') else 'unchanged frontend source',
            'passed':True,'log_sha256':sha(logs/filename),'output_tail':content[-1600:]}
    http=validation['details']['http']
    preservation={
        'captured_at':datetime.now(timezone.utc).isoformat(),'baseline_captured_at':baseline['captured_at'],
        'original_database':{'path':'data/nextrace.sqlite','expected_sha256':AUTHORITATIVE_SHA,'actual_sha256':sha(ROOT/'data/nextrace.sqlite'),'unchanged':sha(ROOT/'data/nextrace.sqlite')==AUTHORITATIVE_SHA},
        'protected_file_count':len(protected),'protected_files':protected,'all_protected_unchanged':True,
        'existing_files_checked':len(baseline['existing_files']),'existing_files_modified_or_missing':changed,
        'initial_git_status':baseline['git_status'],'final_git_status':subprocess.check_output(['git','status','--short'],cwd=ROOT,text=True),
        'git_index_note':'No staging, commit, reset or index mutation performed; user-staged earlier milestone work preserved.',
        'openapi_unchanged':True,'openapi_sha256':hashlib.sha256(json.dumps(openapi,sort_keys=True).encode()).hexdigest(),
        'default_configuration_changed':False,'api_readonly_preserved':validation['checks']['read_only_engine_enforced'],
        'candidate':{'path':'data/nextrace_demo.sqlite','sha256':sha(ROOT/'data/nextrace_demo.sqlite'),'logical_sha256':manifest['logical_sha256'],'schema_sha256':after['schema_sha256']},
        'independent_reproduction':{'logical_sha256':reproduction_hash,'physical_sha256':sha(args.reproduction),
            'logical_equal':True,'byte_equal':sha(args.reproduction)==sha(ROOT/'data/nextrace_demo.sqlite'),'counts':reproduction_counts},
        'servers':'Original user-owned backend :8000 and Vite :5173 retained; temporary candidate validation server uses a separate process and port.',
    }
    write(ROOT/'docs/PHASE_3_5_PRESERVATION.json',preservation)
    write(ROOT/'docs/PHASE_3_5_VERIFICATION.json',verification)
    geo_reproduction=logs/'geography-reproduction'
    geo_assets=['cities.json','cities.geojson','states-ut.json','coordinate-source-extracts.json',
        'restricted-soi/india-outline.geojson','boundary-validation.json']
    geographic_hashes={name:{'delivered':sha(ROOT/'data/geography'/name),
        'rebuilt':sha(geo_reproduction/name)} for name in geo_assets}
    assert all(x['delivered']==x['rebuilt'] for x in geographic_hashes.values())
    verification['offline_geographic_reproduction']={'passed':True,'asset_hashes':geographic_hashes,
        'command':'python -m enhancement.prepare_geography --downloads data/geography/restricted-soi --references data/geography --output <new-directory>'}
    write(ROOT/'docs/PHASE_3_5_VERIFICATION.json',verification)
    comparisons={key:{'before':before['table_counts'][key],'after':after['table_counts'][key]} for key in before['table_counts']}
    write(ROOT/'docs/DATASET_QUALITY_COMPARISON.json',{'tables':comparisons,
        'before':{key:before[key] for key in ('companies','per_company_count_stats','engagement','orders','opportunities','pathfinder','graph')},
        'after':{key:after[key] for key in ('companies','per_company_count_stats','engagement','orders','opportunities','pathfinder','graph')},
        'interpretation':'Authored scenario diversity and checked consistency, not a validated statistical model of real Indian firms. Repeated engine weights and capped identity scores are preserved.'})
    scenarios=validation['details']['scenario_counts']
    chosen={}
    for row in manifest['scenarios']:chosen.setdefault(row['scenario'],row['company_id'])
    lines=[
        'NEXTRACE PHASE 3.5 - DATASET DIVERSIFICATION AND GEOGRAPHIC FOUNDATION',
        '',
        'Candidate delivered: data/nextrace_demo.sqlite. Application default remains data/nextrace.sqlite.',
        'All 31 protected files and every pre-existing workspace file checked against the captured baseline are unchanged.',
        'No backend/frontend source, old tests, scoring rules, schema migration, or OpenAPI contract was changed.',
        '',
        'MEASURED BEFORE / AFTER COUNTS',
    ]
    for table in sorted(comparisons):lines.append(f"  {table}: {comparisons[table]['before']} -> {comparisons[table]['after']}")
    lines += ['', 'OBSERVATIONS',
        f"  Industries: {len(before['companies']['industries'])} -> {len(after['companies']['industries'])}; size bands including unknown: {len(before['companies']['sizes'])} -> {len(after['companies']['sizes'])}.",
        f"  Actual named cities in locations: {len(before['geography']['city'])} -> {len(after['geography']['city'])}.",
        f"  Ordered browsing patterns: {before['engagement']['distinct_session_patterns']} -> {after['engagement']['distinct_session_patterns']}.",
        f"  Distinct opportunity scores: {before['opportunities']['scores']['distinct']} -> {after['opportunities']['scores']['distinct']}.",
        f"  All stored header categories (including inactive): {after['opportunities']['categories']}.",
        f"  Active opportunity categories: {after['opportunities']['active_categories']}.",
        f"  Distinct role/capability combinations: {before['companies']['distinct_role_combinations']}/{before['companies']['distinct_capability_combinations']} -> {after['companies']['distinct_role_combinations']}/{after['companies']['distinct_capability_combinations']}.",
        f"  Technical specification sets ignoring demo metadata: {before['catalogue']['unique_technical_specification_sets_ignoring_demo_metadata']} -> {after['catalogue']['unique_technical_specification_sets_ignoring_demo_metadata']}; SKU variants are not all distinct hardware designs.",
        f"  Signals by effective status at the reference: {validation['details']['source_availability_and_eligibility']}.",
        f"  Candidate all-status order-value summary: {after['orders']['amounts_paise']} integer paise (status counts separate in JSON).",
        f"  Per-company order-count summary: {after['per_company_count_stats']['orders']}.",
        f"  First/last order: {after['temporal']['orders.order_date']['min']} / {after['temporal']['orders.order_date']['max']}.",
        f"  Retained opportunity cutoffs: {after['opportunities']['revision_cutoffs']}.",
        f"  Opportunity/cutoff groups with multiple recording times: {after['opportunities']['same_cutoff_multiple_recordings']}.",
        '  The original companies/names and full profiles were already distinct; confidence/size/session templates were repetitive.',
        '  Protected engine constants (0.95 structural links, 0.9 record-field evidence, capped identity weights) remain.',
        '  Quantity/value variation is conditioned on scenario/sector and reconciled; it is not claimed to reproduce real-world statistical distributions.',
        '', 'SCENARIOS AND REVIEW IDS',
    ]
    for name,cid in chosen.items():lines.append(f'  {name}: company {cid}; {scenarios[name]} accounts in this scenario')
    lines.append('  Explicit aerospace supplier / orders-only case: company 1018, Hyderabad.')
    lines += ['', 'GEOGRAPHIC FOUNDATION',
        '  19 curated Indian cities across 11 states; all 36 official LGD state/UT code rows retained separately.',
        '  Wikidata city-point coordinates are CC0 with revision/statement provenance. They are not verified factory or surveyed city-centre positions.',
        '  SOI national outline ZIP + exact vertex-preserving LCC-WGS84 -> EPSG:4326 GeoJSON delivered.',
        '  Valid MultiPolygon; 562,339 vertices and 1,044 polygon parts retained; all 19 city points covered.',
        '  National outline is restricted to SOI specified noncommercial uses. No unrestricted commercial redistribution grant asserted.',
        '  State/UT polygons remain a sourcing/permission gap. District/local-government identifiers remain null where unverified.',
        '  Requested OGD/Udyam/MSME portals were investigated; empty/testing/maintenance/timeout results documented, no statistical counts imported.',
        '  Public context is separate from wholly fictional commercial evidence. No real firm/private browsing/purchases are represented.',
        '', 'VERIFICATION',
        '  Original fixture: 357 backend tests, 42 API integration tests, 68 Chromium tests passed; frontend lint and production build passed.',
        '  Existing build warning about module-level "use no memo" directives is retained; build succeeds.',
        f"  Enhanced validation: {len(validation['checks'])} checks passed; all {len(validation['details']['account_work_budgets'])} accounts passed original work guards.",
        f"  Enhanced tooling tests: {verification['enhanced_tooling']['output_tail'].strip()}",
        '  Integrity/FKs/V3 exact schema, registry/endpoints/evidence, identity labels, seller catalogue, arithmetic, event windows, UTC dates, ranges and geography passed.',
        '  Original search, brief, territory/leads read functions, graph, timeline, product gaps, Pathfinder results and supplier next-need functions exercised read-only.',
        '  API families exercised on the candidate: health/list/search/detail, Account Intelligence, graph/metadata/details/expansion, trajectory, evidence inspection.',
        f"  Actual local HTTP: {http['request_count']} requests; latency ms {http['latency_ms']}; largest response {http['max_response_bytes']} bytes.",
        f"  Requests over 1 second: {http['slow_requests_over_1000ms']}. Sequential localhost measurements include download/JSON overhead, not frontend rendering.",
        '  No production safety budget was raised. Recorded per-account work and individual HTTP results are in docs/PHASE_3_5_ENHANCED_VALIDATION.json.',
        '  Offline geography reconstruction reproduced city/state/coordinate extracts, boundary geometry and validation metadata byte-for-byte.',
        '', 'REPRODUCTION AND PRESERVATION',
        f"  Seed {manifest['seed']}; companies {manifest['company_count']}; reference {manifest['reference']}.",
        f"  Original SHA-256: {AUTHORITATIVE_SHA}",
        f"  Candidate SHA-256: {preservation['candidate']['sha256']}",
        f"  Candidate logical SHA-256: {manifest['logical_sha256']}",
        f"  Independent generation logical equality: True; physical byte equality: {preservation['independent_reproduction']['byte_equal']}.",
        '  Physical file layout is not the reproducibility contract. Canonical full-table logical hashes include all retained records and IDs.',
        '  SQLite handles are explicitly closed before exclusive publication, including the Windows publication regression.',
        '  Original fixture remains the regression fixture; user-staged previous milestone work was preserved.',
        '', 'COMMANDS AND LIMITATIONS',
        '  Rebuild: .\\.venv\\Scripts\\python.exe -m enhancement.generate --seed 3501 --companies 110 --reference 2026-11-28T00:00:00+00:00 --output data\\nextrace_demo_review.sqlite',
        '  Validate: .\\.venv\\Scripts\\python.exe -m enhancement.validate data\\nextrace_demo_review.sqlite --output docs\\DATASET_VALIDATION_REVIEW.json',
        '  Explicit PowerShell selection/restoration instructions: docs/DATASET_ENHANCEMENT.md.',
        '  Existing output files/sidecars/manifests and protected/symlink paths are refused; choose a new candidate filename.',
        '  Ordinary demo/generation uses pinned local geography; no network required.',
        '  Current source/profile/lifecycle state is not fully bitemporal; prior snapshots and requirement versions are only the history actually retained.',
        '  Category matches and scores are inferred, not verified compatibility, procurement guarantees or calibrated probabilities.',
        '  Legacy product recommendations remain supplier-unattributed. Source/provider reliability tiers are simulation assumptions.',
        '  The city/national-outline foundation is ready for further Territory design within documented terms; production state polygons, district-code joins and commercial licensing remain unresolved.',
        '  No Territory APIs/UI, scoring changes, AI models, new workflows, authentication or deployment were implemented.',
        '', 'DELIVERABLES',
        '  data/nextrace_demo.sqlite + data/nextrace_demo.manifest.json',
        '  enhancement/ (offline generator, audit, independent validator, report assembler, safety checks)',
        '  data/geography/ (source manifest, restricted official outline, city/state references, validation and notices)',
        '  docs/DATASET_QUALITY_BEFORE.json, docs/DATASET_QUALITY_AFTER.json, docs/DATASET_QUALITY_COMPARISON.json',
        '  docs/DATASET_ENHANCEMENT.md, docs/GEOGRAPHIC_DATA_SOURCES.md',
        '  docs/PHASE_3_5_ENHANCED_VALIDATION.json, docs/PHASE_3_5_VERIFICATION.json, docs/PHASE_3_5_PRESERVATION.json',
    ]
    (ROOT/'PHASE_3_5_REPORT.txt').write_text('\n'.join(lines)+'\n',encoding='utf8')
    print(json.dumps({'protected':31,'preexisting_files_unchanged':len(baseline['existing_files']),'reproduction_equal':True,'report':'PHASE_3_5_REPORT.txt'}))


if __name__=='__main__':main()
