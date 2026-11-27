"""Migrate the preserved version-1 backup, verify all old values, and repeat safely."""
import hashlib
import json
import sqlite3
import tempfile
from pathlib import Path
from sqlalchemy.orm import Session
from nextrace.db import connect,SCHEMA_VERSION
from nextrace.models import Base
from nextrace.analytics import refresh_opportunities
from nextrace.identity import enrich_identity_provenance
from nextrace.graph import materialize


def original_rows(connection):
    result={}
    for (name,) in connection.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"):
        columns=[c[1] for c in connection.execute(f'PRAGMA table_info("{name}")')]
        records=connection.execute(f'SELECT * FROM "{name}" ORDER BY rowid').fetchall()
        result[name]=(columns,records)
    return result


def verify():
    result={}
    with tempfile.TemporaryDirectory() as temp:
        target=Path(temp)/'migrate.sqlite'
        with sqlite3.connect('data/nextrace.sqlite.pre-v2.bak') as src, sqlite3.connect(target) as dst:
            baseline=original_rows(src)
            src.backup(dst)
        engine=connect(target)
        with sqlite3.connect(target) as connection:
            result['version_advanced_to_current']=connection.execute('PRAGMA user_version').fetchone()[0]==SCHEMA_VERSION
            result['every_original_value_preserved']=all(
                connection.execute('SELECT '+','.join('"'+c+'"' for c in columns)+f' FROM "{table}" ORDER BY rowid').fetchall()==records
                for table,(columns,records) in baseline.items())
            result['foreign_keys_valid']=not connection.execute('PRAGMA foreign_key_check').fetchall()
            migrated_schema=connection.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        engine.dispose()
        second=connect(target)
        with sqlite3.connect(target) as connection:
            result['repeat_migration_safe']=connection.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()==migrated_schema
        # Normal upgrade entry points can enrich the migrated database without reseeding.
        with Session(second) as s,s.begin():
            enrich_identity_provenance(s)
            materialize(s)
            refresh_opportunities(s,'2026-11-26T00:00:00+00:00')
        second.dispose()
        empty=connect(Path(temp)/'empty.sqlite')
        with empty.connect() as connection:
            result['fresh_initialization_supported']=set(connection.exec_driver_sql("SELECT name FROM sqlite_master WHERE type='table'").scalars())==set(Base.metadata.tables)
        empty.dispose()
    assert all(result.values()),result
    return result

if __name__=='__main__':
    result=verify()
    Path('migration_test_results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
