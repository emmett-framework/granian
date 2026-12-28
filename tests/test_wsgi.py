import os

import pytest
from punkreq import asyncio as punkreq


@pytest.mark.asyncio
@pytest.mark.skipif(bool(os.getenv('PGO_RUN')), reason='PGO build')
@pytest.mark.parametrize('runtime_mode', ['mt', 'st'])
async def test_scope(wsgi_server, runtime_mode):
    payload = 'body_payload'
    async with wsgi_server(runtime_mode) as port:
        res = await punkreq.post(
            f'http://localhost:{port}/info?test=true',
            content=payload,
            headers=[('test', 'val1'), ('test', 'val2'), ('x-granian-test', 'yup')],
        )
        await res.read()

    assert res.status_code == 200
    assert res.headers['content-type'] == 'application/json'

    data = await res.json()
    assert data['scheme'] == 'http'
    assert data['method'] == 'POST'
    assert data['path'] == '/info'
    assert data['query_string'] == 'test=true'
    assert data['headers']['HTTP_HOST'] == f'localhost:{port}'
    assert data['content_length'] == str(len(payload))
    assert data['headers']['HTTP_TEST'] == 'val1,val2'
    assert data['headers']['HTTP_X_GRANIAN_TEST'] == 'yup'


@pytest.mark.asyncio
@pytest.mark.parametrize('runtime_mode', ['mt', 'st'])
async def test_body(wsgi_server, runtime_mode):
    async with wsgi_server(runtime_mode) as port:
        res = await punkreq.post(f'http://localhost:{port}/echo', content='test')
        await res.read()

    assert res.status_code == 200
    assert await res.text() == 'test'


@pytest.mark.asyncio
@pytest.mark.skipif(not bool(os.getenv('PGO_RUN')), reason='not PGO build')
@pytest.mark.parametrize('runtime_mode', ['mt', 'st'])
async def test_body_large(wsgi_server, runtime_mode):
    data = ''.join([f'{idx}test'.zfill(8) for idx in range(0, 5000)])
    async with wsgi_server(runtime_mode) as port:
        res = await punkreq.post(f'http://localhost:{port}/echo', content=data)
        await res.read()

    assert res.status_code == 200
    assert await res.text() == data


@pytest.mark.asyncio
@pytest.mark.parametrize('runtime_mode', ['mt', 'st'])
async def test_iterbody(wsgi_server, runtime_mode):
    async with wsgi_server(runtime_mode) as port:
        res = await punkreq.get(f'http://localhost:{port}/iterbody')
        await res.read()

    assert res.status_code == 200
    assert await res.text() == 'test' * 3


@pytest.mark.asyncio
@pytest.mark.skipif(bool(os.getenv('PGO_RUN')), reason='PGO build')
@pytest.mark.parametrize('runtime_mode', ['mt', 'st'])
async def test_app_error(wsgi_server, runtime_mode):
    async with wsgi_server(runtime_mode) as port:
        res = await punkreq.get(f'http://localhost:{port}/err_app')
        await res.read()

    assert res.status_code == 500
