"""Transactional sequential upgrades preserving source rows and primary keys."""
from pathlib import Path
import sqlite3
from sqlalchemy.schema import CreateTable, CreateIndex
from ..models import Base

SCHEMA_VERSION=3
NEW_TABLES={
 2:('project_requirements','requirement_product_matches','identity_match_evidence','opportunity_revisions'),
 3:('company_roles','company_capabilities','company_offerings','product_categories','prospect_requests',
    'prospect_request_products','prospect_request_companies','prospect_evaluations','prospect_recommendations','prospect_recommendation_evidence')}
SQL_FILES={2:'002_project_intelligence.sql',3:'003_opportunity_pathfinder.sql'}


def execute_script(connection,sql):
    statement=''
    for line in sql.splitlines(keepends=True):
        statement+=line
        if sqlite3.complete_statement(statement):
            connection.exec_driver_sql(statement)
            statement=''
    if statement.strip():
        raise RuntimeError('Incomplete migration SQL')


def migrate(engine,path):
    with engine.connect() as connection:
        connection.exec_driver_sql('BEGIN IMMEDIATE')
        try:
            version=connection.exec_driver_sql('PRAGMA user_version').scalar()
            if version==SCHEMA_VERSION:
                connection.rollback()
                return
            tables=set(connection.exec_driver_sql("SELECT name FROM sqlite_master WHERE type='table'").scalars())
            if not tables and version==0:
                Base.metadata.create_all(connection)
                # Trigger rules also protect ORM-independent writes on fresh databases.
                script=Path(__file__).with_name(SQL_FILES[3]).read_text()
                execute_script(connection,script[script.index('CREATE TRIGGER'):])
            else:
                if version not in (1,2):
                    raise RuntimeError(f'Unsupported existing schema version {version}')
                backup=Path(str(path)+f'.pre-v{version+1}.bak')
                if not backup.exists():
                    with sqlite3.connect(str(path)) as src,sqlite3.connect(backup) as dst:
                        src.backup(dst)
                for target in range(version+1,SCHEMA_VERSION+1):
                    execute_script(connection,Path(__file__).with_name(SQL_FILES[target]).read_text())
                    for name in NEW_TABLES[target]:
                        table=Base.metadata.tables[name]
                        connection.execute(CreateTable(table))
                        for index in table.indexes:
                            connection.execute(CreateIndex(index))
            if connection.exec_driver_sql('PRAGMA foreign_key_check').all():
                raise RuntimeError('Foreign key violations detected during migration')
            connection.exec_driver_sql(f'PRAGMA user_version={SCHEMA_VERSION}')
            connection.commit()
        except Exception:
            connection.rollback()
            raise
