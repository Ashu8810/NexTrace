"""Export only reachable additive Phase 4 response schemas from actual FastAPI."""
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'backend'))
from app.main import app

document=app.openapi()
paths={p:v for p,v in document['paths'].items() if '/territories/' in p or p.endswith('/geography')}
names=set()
def visit(value):
    if isinstance(value,dict):
        if '$ref' in value:
            name=value['$ref'].rsplit('/',1)[1]
            if name not in names:
                names.add(name);visit(document['components']['schemas'][name])
        for v in value.values():visit(v)
    elif isinstance(value,list):
        for v in value:visit(v)
visit(paths)
out={'openapi':document['openapi'],'info':document['info'],'paths':paths,'components':{'schemas':{k:document['components']['schemas'][k] for k in sorted(names)}}}
(ROOT/'docs/TERRITORY_INTELLIGENCE_SCHEMAS.json').write_text(json.dumps(out,indent=2)+'\n',encoding='utf8')
print('Exported',len(names),'reachable schemas')
