import json
import socket
import time

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.main import create_app
from app.routes import collection
from nextrace import models as m
from nextrace.db import connect
from nextrace.live_import import import_company
from nextrace import web_collect as web


def draft():
    return {'url': 'https://industrial.test/about', 'collected_at': '2026-11-29T10:00:00+00:00',
        'provider': 'metadata', 'content_hash': 'a' * 64,
        'facts': [{'field': 'name', 'value': 'Industrial Controls', 'quote': 'Industrial Controls'},
                  {'field': 'description', 'value': 'We make industrial controllers.', 'quote': 'We make industrial controllers.'}]}


@pytest.fixture
def live(tmp_path, monkeypatch):
    path = tmp_path / 'live.sqlite'
    engine = connect(path)
    monkeypatch.setenv('NEXTRACE_LIVE_DATABASE_PATH', str(path))
    with TestClient(create_app(Settings(path))) as client:
        yield engine, client
    engine.dispose()


def test_metadata_and_jsonld_do_not_take_product_name():
    html = '''<meta property="og:site_name" content="Controls &amp; Co">
      <meta name="description" content="Industrial automation components and robotics.">
      <script type="application/ld+json">{"@type":"Product","name":"Wrong Name"}</script>
      <p>''' + ('Robotics components. ' * 20) + '</p>'
    text, facts = web.parse_page(html)
    assert next(f.value for f in facts if f.field == 'name') == 'Controls & Co'
    assert 'Controls & Co' in text


@pytest.mark.parametrize('url', ['http://example.com', 'https://localhost/', 'https://user:pass@example.com',
    'https://127.0.0.1/', 'https://example.com:444/', 'https://example.com/?secret=x'])
def test_reject_unsafe_urls(url):
    with pytest.raises(web.CollectionError):
        web.public_url(url)


def test_pin_connection_rejects_changed_dns(monkeypatch):
    calls = iter([[('x', 'x', 'x', 'x', ('93.184.216.34', 443))], [('x', 'x', 'x', 'x', ('127.0.0.1', 443))]])
    monkeypatch.setattr(socket, 'getaddrinfo', lambda *a, **kw: next(calls))
    with pytest.raises(web.CollectionError, match='non-public'):
        web._request(None, 'https://industrial.test/', time.monotonic()+5)


def test_quote_validation_rejects_fabricated_facts(monkeypatch):
    monkeypatch.setattr(web, 'public_url', lambda u: u)
    html = '<meta property="og:site_name" content="Controls Co"><p>' + ('Automation components. ' * 20) + '</p>'
    monkeypatch.setattr(web, '_request', lambda client, url, deadline, **kw:
        (url, 'text/plain', 'User-agent: *\nAllow: /') if url.endswith('robots.txt') else (url, 'text/html', html))
    monkeypatch.setattr(web, 'claude_extract', lambda text: [web.Fact(field='name', value='Controls Co', quote='Controls Co'),
        web.Fact(field='industry', value='Aerospace', quote='Made up aerospace claim')])
    result = web.collect('https://industrial.test/', 'claude')
    assert [f['field'] for f in result['facts']] == ['name']


def test_robots_block_before_page_fetch(monkeypatch):
    monkeypatch.setattr(web, 'public_url', lambda u: u)
    calls = []
    def fetch(client, url, deadline):
        calls.append(url)
        return url, 'text/plain', 'User-agent: *\nDisallow: /'
    monkeypatch.setattr(web, '_request', fetch)
    with pytest.raises(web.CollectionError, match='disallows'):
        web.collect('https://industrial.test/')
    assert len(calls) == 1


def test_duplicate_import_preserves_history_and_has_no_fake_activity(live):
    engine, client = live
    first = import_company(engine, draft())
    changed = draft()
    changed['collected_at'] = '2026-11-29T11:00:00+00:00'
    changed['facts'][1]['value'] = changed['facts'][1]['quote'] = 'We also make sensors.'
    second = import_company(engine, changed)
    assert first['created'] and not second['created']
    assert first['company_id'] == second['company_id']
    with Session(engine) as s:
        assert s.scalar(select(func.count()).select_from(m.Company)) == 1
        for model in [m.Order, m.WebSession, m.Opportunity, m.Contact]:
            assert s.scalar(select(func.count()).select_from(model)) == 0
        assert s.scalar(select(func.count()).select_from(m.Evidence).where(m.Evidence.attribute_name == 'description')) == 2
        assert s.scalar(select(m.Source.kind)) == 'public'
    assert client.get('/api/companies/1/brief').status_code == 200
    assert client.get('/api/companies/1/graph').status_code == 200
    assert client.get('/api/companies/1/evidence').status_code == 200


def test_preview_import_requires_review_token_and_local_operator(live, monkeypatch):
    _, client = live
    monkeypatch.setattr(collection, 'collect', lambda *a: draft())
    assert client.post('/api/collection/preview', json={'url': draft()['url']}).status_code == 403
    headers = {'X-NexTrace-Import': '1'}
    assert client.post('/api/collection/preview', json={'url': draft()['url']},
        headers={**headers, 'Origin': 'https://hostile.test'}).status_code == 403
    result = client.post('/api/collection/preview', json={'url': draft()['url']}, headers=headers)
    assert result.status_code == 200
    token = result.json()['token']
    assert client.post('/api/collection/import', json={'token': token}, headers=headers).status_code == 200
    assert client.post('/api/collection/import', json={'token': token}, headers=headers).status_code == 404


def test_capabilities_import_into_existing_schema_and_graph(live):
    engine, client = live
    data = draft()
    data['provider'] = 'claude'
    data['facts'].append({'field': 'capability', 'value': 'Industrial PCB assembly',
                          'quote': 'Industrial PCB assembly'})
    result = import_company(engine, data)
    with Session(engine) as session:
        capability = session.scalar(select(m.CompanyCapability))
        assert capability.kind == 'specialisation'
        assert isinstance(capability.details, str)
        assert 'Unverified public website claim' in capability.details
        assert session.scalar(select(m.Evidence).where(m.Evidence.id == capability.evidence_id)).verification_status == 'unverified'
        edge = session.scalar(select(m.GraphEdge).where(m.GraphEdge.relationship_type == 'COMPANY_HAS_CAPABILITY'))
        assert edge is not None
    for section in ('brief', 'graph', 'identity', 'evidence'):
        assert client.get(f"/api/companies/{result['company_id']}/{section}").status_code == 200


def test_cannot_write_demo_database(client, monkeypatch):
    monkeypatch.setattr(collection, 'collect', lambda *a: draft())
    headers = {'X-NexTrace-Import': '1'}
    token = client.post('/api/collection/preview', json={'url': draft()['url']}, headers=headers).json()['token']
    assert client.post('/api/collection/import', json={'token': token}, headers=headers).status_code == 409


def test_claude_failure_is_explicit(monkeypatch):
    monkeypatch.delenv('ANTHROPIC_API_KEY', raising=False)
    with pytest.raises(web.CollectionError, match='Configure'):
        web.claude_extract('Company page')


def test_claude_sends_only_source_text_and_validates_schema(monkeypatch):
    monkeypatch.setenv('ANTHROPIC_API_KEY', 'test-secret-not-a-real-key')
    monkeypatch.setenv('ANTHROPIC_MODEL', 'test-model')
    def post(url, **kwargs):
        assert url == 'https://api.anthropic.com/v1/messages'
        assert kwargs['headers']['x-api-key'] == 'test-secret-not-a-real-key'
        assert kwargs['json']['model'] == 'test-model'
        assert kwargs['json']['messages'][0]['content'] == 'Controls Co makes sensors.'
        assert kwargs['json']['output_config']['format']['type'] == 'json_schema'
        schema = kwargs['json']['output_config']['format']['schema']
        assert schema['additionalProperties'] is False
        assert schema['properties']['facts']['items']['properties']['field']['enum'] == [
            'name', 'description', 'industry', 'company_size', 'capability']
        assert 'maxLength' not in json.dumps(schema)
        assert 'test-secret' not in json.dumps(kwargs['json'])
        class Response:
            status_code = 200
            def json(self):
                return {'stop_reason': 'end_turn', 'content': [{'type': 'text', 'text': json.dumps({
                    'facts': [{'field': 'name', 'value': 'Controls Co', 'quote': 'Controls Co'}]})}]}
        return Response()
    monkeypatch.setattr(web.httpx, 'post', post)
    assert web.claude_extract('Controls Co makes sensors.')[0].value == 'Controls Co'
