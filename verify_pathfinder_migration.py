"""Verify migration 2 -> 3 preserves every original column value and is repeatable."""
import sqlite3,json,tempfile
from pathlib import Path
from nextrace.db import connect


def verify():
    checks={}
    with tempfile.TemporaryDirectory() as temp:
        target=Path(temp)/'migrate.sqlite'
        with sqlite3.connect('data/nextrace.sqlite.pre-v3.bak') as src,sqlite3.connect(target) as dst:
            original={}
            for (name,) in src.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"):
                columns=[x[1] for x in src.execute(f'PRAGMA table_info("{name}")')]
                original[name]=(columns,src.execute(f'SELECT * FROM "{name}" ORDER BY rowid').fetchall())
            src.backup(dst)
        engine=connect(target)
        with sqlite3.connect(target) as connection:
            checks['migrated_to_version_3']=connection.execute('PRAGMA user_version').fetchone()[0]==3
            checks['all_version_2_values_unchanged']=all(connection.execute('SELECT '+','.join('"'+c+'"' for c in cols)+f' FROM "{name}" ORDER BY rowid').fetchall()==records for name,(cols,records) in original.items())
            checks['foreign_keys_valid']=not connection.execute('PRAGMA foreign_key_check').fetchall()
            checks['suggestion_guard_triggers_exist']=connection.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='trigger' AND name LIKE 'suggested_edges_%'").fetchone()[0]==2
        engine.dispose()
        repeated=connect(target)
        repeated.dispose()
        checks['repeat_connect_safe']=True
        # Unknown existing versions fail before mutation.
        with sqlite3.connect(target) as connection:
            connection.execute('PRAGMA user_version=99')
        try:
            connect(target)
            checks['unknown_version_rejected']=False
        except RuntimeError:
            checks['unknown_version_rejected']=True
    assert all(checks.values()),checks
    return checks

if __name__=='__main__':
    result=verify()
    Path('pathfinder_migration_test_results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
