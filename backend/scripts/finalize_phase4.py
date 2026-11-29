"""Record final Phase 4 verification and authorized regression-test maintenance.

Requires the local baseline and completed run logs. It never updates databases,
tests, the Git index, or application source. One generated Phase 3B HTTP artifact
is restored from its verified pre-test copy because the existing API suite rewrites it.
"""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
import socket
import subprocess
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / 'backend/.pytest_cache/phase4'
baseline = json.loads((CACHE / 'baseline.json').read_text(encoding='utf8'))
CLEANUP = CACHE / 'cleanup'
cleanup_baseline = json.loads((CLEANUP / 'baseline.json').read_text(encoding='utf8'))
TEST_MAINTENANCE = {'backend/tests/test_api.py', 'frontend/tests/browser/workspace.spec.ts'}
CLEANUP_CHANGES = TEST_MAINTENANCE | {
    'backend/scripts/finalize_phase4.py', 'PHASE_4_REPORT.txt',
    'docs/GEOGRAPHIC_INTEGRATION.md', 'docs/PHASE_4_PRESERVATION.json', 'docs/PHASE_4_VERIFICATION.json',
}


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT)


def write(name, value):
    (ROOT / 'docs' / name).write_text(json.dumps(value, indent=2) + '\n', encoding='utf8')


artifact = 'docs/PHASE_3B_LIVE_TRAJECTORY.json'
backup = CLEANUP / 'copies' / artifact
assert digest(backup) == cleanup_baseline['files'][artifact], 'Pre-test artifact backup changed'
if digest(ROOT / artifact) != cleanup_baseline['files'][artifact]:
    (ROOT / artifact).write_bytes(backup.read_bytes())

protected = {p: {'before': h, 'after': digest(ROOT / p)} for p, h in baseline['protected'].items()}
assert all(v['before'] == v['after'] for v in protected.values())
databases = {}
schemas = []
for name, expected in baseline['databases'].items():
    before = digest(ROOT / name)
    with sqlite3.connect((ROOT / name).resolve().as_uri() + '?mode=ro', uri=True) as db:
        db.execute('PRAGMA query_only=ON')
        integrity = [r[0] for r in db.execute('PRAGMA integrity_check')]
        fk = list(db.execute('PRAGMA foreign_key_check'))
        version = db.execute('PRAGMA user_version').fetchone()[0]
        schema = list(db.execute("SELECT type,name,tbl_name,sql FROM sqlite_master WHERE sql IS NOT NULL ORDER BY type,name"))
        tables = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
        counts = {t: db.execute('SELECT COUNT(*) FROM "' + t.replace('"', '""') + '"').fetchone()[0] for t in tables}
    schemas.append(schema)
    after = digest(ROOT / name)
    assert before == after == expected and integrity == ['ok'] and not fk and version == 3
    databases[name] = {'before_sha256': expected, 'after_sha256': after, 'byte_identical': True,
                       'integrity_check': integrity, 'foreign_key_violations': fk, 'user_version': version,
                       'schema_sha256': hashlib.sha256(json.dumps(schema).encode()).hexdigest(), 'table_counts': counts}
assert schemas[0] == schemas[1], 'Original/enhanced schema definitions differ'

index_hash = hashlib.sha256(git('diff', '--cached', '--binary')).hexdigest()
assert index_hash == baseline['index_sha256'], 'User staging changed'
assert index_hash == cleanup_baseline['index_sha256'], 'Cleanup changed user staging'
allowed_changes = {'.gitignore', 'backend/app/main.py', 'frontend/src/App.tsx',
                   'frontend/src/components/AppShell.tsx', 'frontend/src/components/account/BriefSection.tsx',
                   'frontend/src/components/graph/ConstellationCanvas.tsx',
                   'frontend/src/components/graph/GraphWorkspace.tsx',
                   'frontend/src/components/trajectory/TrajectoryWorkspace.tsx'} | TEST_MAINTENANCE
changes = {p: {'before': h, 'after': digest(ROOT / p)} for p, h in baseline['files'].items() if digest(ROOT / p) != h}
assert set(changes) <= allowed_changes, f'Unintended existing-file changes: {set(changes) - allowed_changes}'
legacy_tests = {p: digest(ROOT / p) for p in baseline['files'] if p.startswith(('backend/tests/', 'frontend/tests/'))}
changed_tests = {p for p, h in legacy_tests.items() if h != baseline['files'][p]}
assert changed_tests == TEST_MAINTENANCE, 'Unrelated existing tests changed'
cleanup_changes = {p for p, h in cleanup_baseline['files'].items() if digest(ROOT / p) != h}
assert cleanup_changes <= CLEANUP_CHANGES, f'Cleanup changed unrelated work: {cleanup_changes - CLEANUP_CHANGES}'
contract_baseline = 'docs/PHASE_3B_BASELINE_OPENAPI.json'
assert digest(ROOT / contract_baseline) == baseline['files'][contract_baseline]
restricted_tracked = git('ls-files', 'data/geography/restricted-soi', 'docs/phase4-screenshots').decode().splitlines()
assert not restricted_tracked
restricted_staged = git('diff', '--cached', '--name-only', '--', 'data/geography/restricted-soi', 'docs/phase4-screenshots').decode().splitlines()
assert not restricted_staged
restricted_files = [str(p.relative_to(ROOT)).replace('\\', '/')
                    for folder in ['data/geography/restricted-soi', 'docs/phase4-screenshots']
                    for p in (ROOT / folder).rglob('*') if p.is_file()]
assert restricted_files
for name in restricted_files:
    assert subprocess.run(['git', 'check-ignore', '-q', name], cwd=ROOT).returncode == 0
leaked_geometry = [str(p.relative_to(ROOT)) for folder in ['frontend/public', 'frontend/dist']
                   for p in (ROOT / folder).rglob('*') if p.is_file() and (p.suffix == '.geojson' or 'india-outline' in p.name.lower())]
assert not leaked_geometry

with urlopen('http://127.0.0.1:8000/openapi.json', timeout=15) as response:
    current = json.load(response)
old = baseline['openapi']
changed_paths = [p for p, spec in old['paths'].items() if current['paths'].get(p) != spec]
changed_schemas = [p for p, spec in old['components']['schemas'].items() if current['components']['schemas'].get(p) != spec]
assert not changed_paths and not changed_schemas
with urlopen('http://127.0.0.1:8000/api/territories/overview', timeout=30) as response:
    restored = json.load(response)
assert restored['metrics']['company_count'] == 110
assert restored['as_of'] == '2026-11-28T00:00:00Z' and restored['reference_mode'] == 'configured'
with urlopen('http://127.0.0.1:8000/api/territories/metadata', timeout=30) as response:
    restored_metadata = json.load(response)
assert restored_metadata['map_asset']['available'] is False
ports = {}
for port in [8000, 5173, 8002, 8003, 5174]:
    try:
        with socket.create_connection(('localhost', port), timeout=.3):
            ports[str(port)] = True
    except OSError:
        ports[str(port)] = False
assert ports == {'8000': True, '5173': True, '8002': False, '8003': False, '5174': False}
startup = json.loads((CACHE / 'original-server-startup.json').read_text(encoding='utf8'))

preservation = {'captured_at': datetime.now(timezone.utc).isoformat(), 'baseline_captured_at': baseline['captured_at'],
                'databases': databases, 'protected_file_count': len(protected), 'protected_files': protected,
                'all_protected_byte_identical': True, 'original_enhanced_schema_equal': True,
                'preexisting_files_checked': len(baseline['files']), 'intentional_existing_file_changes': changes,
                'legacy_test_files_checked': len(legacy_tests), 'legacy_test_hashes': legacy_tests,
                'existing_test_sources_unchanged': False,
                'authorized_test_maintenance': sorted(TEST_MAINTENANCE),
                'all_unrelated_existing_test_sources_unchanged': True,
                'pre_phase4_contract_baseline_unchanged': contract_baseline,
                'cleanup_baseline_captured_at': cleanup_baseline['captured_at'],
                'cleanup_preexisting_files_checked': len(cleanup_baseline['files']),
                'cleanup_allowed_modified_files': sorted(CLEANUP_CHANGES),
                'all_other_incoming_staged_and_unstaged_work_preserved': True,
                'generated_phase3b_http_artifact_restored': artifact,
                'git_index': {'before_sha256': baseline['index_sha256'], 'after_sha256': index_hash, 'unchanged': True},
                'restricted_assets_tracked': restricted_tracked, 'restricted_assets_and_screenshots_git_ignored': True,
                'restricted_assets_staged': restricted_staged, 'restricted_files_checked': sorted(restricted_files),
                'restricted_geometry_in_frontend_public_or_dist': leaked_geometry,
                'old_openapi_paths_checked': len(old['paths']), 'old_openapi_schemas_checked': len(old['components']['schemas']),
                'changed_old_openapi_paths': changed_paths, 'changed_old_openapi_schemas': changed_schemas,
                'new_openapi_paths': sorted(set(current['paths']) - set(old['paths'])),
                'initial_server_environment': startup['environment'],
                'restored_port8000_company_count': restored['metrics']['company_count'],
                'restored_port8000_reference': restored['as_of'],
                'restored_port8000_reference_mode': restored['reference_mode'],
                'restored_port8000_local_map_opt_in': False,
                'listening_ports_after_owned_server_cleanup': ports,
                'permanent_configuration_files_changed': False, 'git_staged_or_committed_or_pushed_by_phase4': False}
write('PHASE_4_PRESERVATION.json', preservation)

checks = [
    ('backend', '388 passed', 'python -m pytest backend/tests -q', '388 passed, including all 31 new territory tests; original fixtures and temporary enhanced copies'),
    ('enhancement', '12 passed', 'python -m pytest enhancement/tests -q', '12 existing enhanced dataset-tooling safety tests passed'),
    ('existing-api', 'pass 42', 'npm run test:api', '42 passed against original fixture at current UTC'),
    ('territory-api', 'pass 10', 'node --test scripts/territory.integration.mjs', '10 passed against enhanced 8002 / original 8003'),
    ('existing-browser', '69 passed', 'npx playwright test', 'Complete 69-case suite passed against original fixture; includes unchanged account lazy-loading test'),
    ('focused-browser', '3 passed', 'npx playwright test --grep "implemented territory and trajectory|all planned modules|all seven URL sections"', '3 passed: functional implemented routes, remaining placeholders, unchanged account lazy-loading regression'),
    ('territory-browser', '14 passed', 'npx playwright test --config playwright.territory.config.ts', 'Complete 14-case geography suite passed against enhanced fixture'),
    ('lint', 'eslint .', 'npm run lint', 'passed, exit 0'),
    ('build', 'built in', 'npm run build', 'passed strict TypeScript and production build, exit 0; dependency module directive warning remains'),
    ('types', '', 'node frontend/scripts/generate-territory-types.mjs --check', 'generated contract check passed, exit 0'),
]
runs = []
for name, token, command, result in checks:
    path = CLEANUP / (name + '.log')
    content = path.read_text(encoding='utf8', errors='replace')
    execution = json.loads((CLEANUP / (name + '.result.json')).read_text(encoding='utf-8-sig'))
    assert execution['exit_code'] == 0, f'Final verification failed: {name}'
    assert token in content, f'Missing successful/completed run evidence: {name}'
    runs.append({'command': command, 'result': result, 'log': str(path.relative_to(ROOT)).replace('\\', '/'),
                 'exit_code': execution['exit_code'], 'log_sha256': digest(path), 'tail': content.splitlines()[-10:]})
http = json.loads((ROOT / 'docs/PHASE_4_HTTP_VERIFICATION.json').read_text(encoding='utf8'))
assert len(http['requests']) == 83 and all(r['status'] == 200 for r in http['requests'])
captures = json.loads((ROOT / 'docs/phase4-screenshots/capture-results.json').read_text(encoding='utf8'))
assert not captures['errors'] and captures['screenshots'] == 6
demonstrations = json.loads((ROOT / 'docs/PHASE_4_DEMONSTRATIONS.json').read_text(encoding='utf8'))
assert len(demonstrations['requests']) == 13 and all(r['status'] == 200 for r in demonstrations['requests'])
verification = {'captured_at': datetime.now(timezone.utc).isoformat(), 'runs': runs,
                'live_http': {'requests': len(http['requests']), 'all_status_200': True, 'summary': http['summary'],
                              'captured_at': http['captured_at'], 'stage': 'Preserved implementation performance/demo run; final HTTP integration suites are recorded in runs.',
                              'details': 'docs/PHASE_4_HTTP_VERIFICATION.json'},
                'additional_demonstrations': {'requests': 13, 'all_status_200': True, 'accounts': 9,
                                             'captured_at': demonstrations['captured_at'],
                                             'details': 'docs/PHASE_4_DEMONSTRATIONS.json'},
                'screenshots': [{'path': str(p.relative_to(ROOT)).replace('\\', '/'), 'sha256': digest(p)}
                                for p in sorted((ROOT / 'docs/phase4-screenshots').glob('*.png'))],
                'screenshot_review': 'All six actual images visually reviewed; national outline, selected-city panel, supplier coverage, mini-map and both geographic workspaces readable; local restricted review only.',
                'remaining_legacy_assertion_conflicts': [], 'remaining_failures': [],
                'legacy_browser_result_interpretation': 'All 69 cases passed in one complete final run. The former navigation case retains unfinished-module placeholder assertions, with one additional case covering functional Territory and standalone Trajectory navigation, refresh, live data, search and account drill-down. The account lazy-loading case passed unchanged in both focused and complete runs.',
                'existing_tests_or_assertions_modified': True,
                'authorized_test_maintenance': sorted(TEST_MAINTENANCE),
                'cleanup_modified_files': sorted(CLEANUP_CHANGES),
                'final_pass_counts': {'backend': 388, 'existing_api': 42, 'territory_http': 10,
                                      'existing_chromium': 69, 'territory_geography_chromium': 14,
                                      'enhanced_dataset_tooling': 12, 'focused_browser': 3},
                'contract_checks': {'exact_current_path_count': 27, 'original_path_definitions_identical': 20,
                                    'original_schema_definitions_identical': 138,
                                    'baseline': contract_baseline, 'baseline_regenerated': False},
                'prior_implementation_verification': 'Earlier implementation run had one obsolete backend assertion and two browser failures; the actual lazy-loading defect was fixed before this cleanup. Those old logs remain under backend/.pytest_cache/phase4 and are superseded by the complete successful cleanup runs recorded here.',
                'interrupted_geography_run': {
                    'log': str((CLEANUP / 'territory-browser-interrupted.log').relative_to(ROOT)).replace('\\', '/'),
                    'log_sha256': digest(CLEANUP / 'territory-browser-interrupted.log'),
                    'result': 'Interrupted before completion; not counted as a completed suite. Superseded by the full final geography run in runs.',
                },
                'generated_type_contract': 'node frontend/scripts/generate-territory-types.mjs --check passed with final source',
                'preservation_manifest': 'docs/PHASE_4_PRESERVATION.json'}
write('PHASE_4_VERIFICATION.json', verification)
final_cleanup_changes = {p for p, h in cleanup_baseline['files'].items() if digest(ROOT / p) != h}
assert final_cleanup_changes == CLEANUP_CHANGES, f'Unexpected final cleanup file set: {final_cleanup_changes}'
print(json.dumps({'protected': len(protected), 'databases_byte_identical': True, 'index_unchanged': True,
                  'preexisting_changes': list(changes), 'old_paths_unchanged': len(old['paths']),
                  'old_schemas_unchanged': len(old['components']['schemas']), 'new_paths': len(preservation['new_openapi_paths']),
                  'unrelated_legacy_tests_unchanged': len(legacy_tests) - len(TEST_MAINTENANCE),
                  'cleanup_modified_files': sorted(final_cleanup_changes), 'remaining_failures': [],
                  'http_requests': len(http['requests'])}, indent=2))
