"""Tests for data tooling, separate from the unchanged 357 backend regressions."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3

import pytest

from enhancement.audit import ROOT, readonly, logical_hash, schema
from enhancement.generate import ORIGINAL, safe_output, clone_empty_schema, simulation_clock


def test_authoritative_output_refused():
    with pytest.raises(ValueError,match='authoritative'):
        safe_output(ORIGINAL)


def test_existing_output_and_manifest_refused(tmp_path):
    target=tmp_path/'candidate.sqlite'
    target.write_bytes(b'user-owned file')
    with pytest.raises(FileExistsError):safe_output(target)
    assert target.read_bytes()==b'user-owned file'
    other=tmp_path/'other.sqlite'
    other.with_suffix('.manifest.json').write_text('{}')
    with pytest.raises(FileExistsError):safe_output(other)


def test_symlink_output_refused(tmp_path,monkeypatch):
    # Exercise the platform-independent refusal without requiring Windows
    # developer-mode privileges to create a physical symlink.
    link=tmp_path/'link.sqlite'
    original=Path.is_symlink
    monkeypatch.setattr(Path,'is_symlink',lambda self:self==link or original(self))
    with pytest.raises(ValueError,match='symlink'):safe_output(link)


@pytest.mark.parametrize('suffix',['-wal','-shm','-journal'])
def test_existing_sidecars_refused(tmp_path,suffix):
    target=tmp_path/'candidate.sqlite'
    Path(str(target)+suffix).touch()
    with pytest.raises(FileExistsError):safe_output(target)


def test_non_sqlite_output_refused(tmp_path):
    with pytest.raises(ValueError):safe_output(tmp_path/'file.txt')


def test_schema_clone_has_no_fixture_records(tmp_path):
    target=tmp_path/'empty.sqlite'
    clone_empty_schema(target)
    with readonly(target) as c, readonly(ORIGINAL) as source:
        assert schema(c)==schema(source)
        assert c.execute('PRAGMA user_version').fetchone()[0]==3
        assert c.execute('SELECT COUNT(*) FROM companies').fetchone()[0]==0
        assert c.execute('SELECT COUNT(*) FROM evidence').fetchone()[0]==0
        with pytest.raises(sqlite3.OperationalError):c.execute('DELETE FROM companies')


def test_read_connections_close_before_windows_publication(tmp_path):
    staging=tmp_path/'staging.sqlite'
    clone_empty_schema(staging)
    with readonly(staging) as c:
        assert c.execute('SELECT COUNT(*) FROM entities').fetchone()[0]==0
    with pytest.raises(sqlite3.ProgrammingError,match='closed'):
        c.execute('SELECT 1')
    output=tmp_path/'candidate.sqlite'
    os.link(staging,output)
    staging.unlink()
    assert output.is_file() and not staging.exists()


def test_simulation_clock_changes_defaults_and_restores():
    from nextrace import models
    before=models.datetime
    with simulation_clock(datetime(2025,1,1,tzinfo=timezone.utc)) as clock:
        assert models.now()=='2025-01-01T00:00:00+00:00'
        clock.current=datetime(2026,1,1,tzinfo=timezone.utc)
        assert models.now()=='2026-01-01T00:00:00+00:00'
    assert models.datetime is before


def test_geography_city_points_have_separate_sources():
    cities=json.loads((ROOT/'data/geography/cities.json').read_text())['cities']
    states=json.loads((ROOT/'data/geography/states-ut.json').read_text())['states']
    assert len(cities)==19 and len(states)==36
    assert len({x['geo_id'] for x in cities})==19
    for city in cities:
        assert city['coordinate_source_id']=='wikidata'
        assert city['administrative_source_id']=='lgd-states'
        assert city['lgd_district_code'] is None
        assert 'facility' in city['coordinate_type']


def test_candidate_logical_hash_when_available():
    candidate=ROOT/'data/nextrace_demo.sqlite'
    if not candidate.exists():pytest.fail('Generate the enhanced candidate before its smoke checks')
    manifest=json.loads(candidate.with_suffix('.manifest.json').read_text())
    with readonly(candidate) as c:
        assert logical_hash(c)==manifest['logical_sha256']
        assert c.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        assert not c.execute('PRAGMA foreign_key_check').fetchall()
        assert c.execute('SELECT COUNT(*) FROM companies WHERE industry="Aerospace"').fetchone()[0]>=1
