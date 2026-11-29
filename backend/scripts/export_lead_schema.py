"""Export reachable Lead Discovery schemas from the actual application OpenAPI."""
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'backend'))
from app.main import app

document = app.openapi()
paths = {k: v for k, v in document['paths'].items() if k.startswith('/api/leads')}
names = set()


def visit(value):
    if isinstance(value, dict):
        if '$ref' in value:
            name = value['$ref'].rsplit('/', 1)[1]
            if name not in names:
                names.add(name)
                visit(document['components']['schemas'][name])
        for item in value.values(): visit(item)
    elif isinstance(value, list):
        for item in value: visit(item)


visit(paths)
output = {'openapi': document['openapi'], 'info': document['info'], 'paths': paths,
          'components': {'schemas': {n: document['components']['schemas'][n] for n in sorted(names)}}}
(ROOT / 'docs/LEAD_DISCOVERY_SCHEMAS.json').write_text(json.dumps(output, indent=2) + '\n', encoding='utf8')
print('Exported', len(names), 'reachable Lead Discovery schemas')
