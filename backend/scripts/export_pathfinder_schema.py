"""Export actual reachable Pathfinder API schemas without modifying application code."""
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'backend'))
from app.main import app
document=app.openapi()
paths={k:v for k,v in document['paths'].items() if '/pathfinder' in k}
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
(ROOT/'docs/OPPORTUNITY_PATHFINDER_SCHEMAS.json').write_text(json.dumps({'openapi':document['openapi'],'info':document['info'],
    'paths':paths,'components':{'schemas':{n:document['components']['schemas'][n] for n in sorted(names)}}},indent=2)+'\n',encoding='utf8')
print('Exported',len(names),'Pathfinder schemas')
