from pathlib import Path
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import Session
from .models import Base, Entity

SCHEMA_VERSION = 3

def connect(path='data/nextrace.sqlite'):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine('sqlite:///' + str(path), connect_args={'timeout': 20})
    @event.listens_for(engine, 'connect')
    def configure(dbapi_connection, _):
        dbapi_connection.execute('PRAGMA foreign_keys=ON')
        dbapi_connection.execute('PRAGMA busy_timeout=20000')
    from .migrations import migrate
    migrate(engine, path)
    with engine.connect() as c:
        c.exec_driver_sql('PRAGMA journal_mode=WAL')
    return engine

def add_entity(session, model, **values):
    entity = Entity(kind=model.__tablename__)
    session.add(entity)
    session.flush()
    row = model(id=entity.id, **values)
    session.add(row)
    session.flush()
    return row
