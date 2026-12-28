import os

import pytest
from punkreq import asyncio as punkreq


@pytest.mark.asyncio
@pytest.mark.skipif(bool(os.getenv('PGO_RUN')), reason='PGO build')
@pytest.mark.parametrize('runtime_mode', ['mt', 'st'])
async def test_scope(asgi_server, runtime_mode):
    async with asgi_server(runtime_mode, ws=False) as port:
        res = await punkreq.get(f'http://localhost:{port}/info?test=true')
        await res.read()

    assert res.status_code == 200
    assert res.headers['content-type'] == 'application/json'

    data = await res.json()
    assert data['asgi'] == {'version': '3.0', 'spec_version': '2.3'}
    assert data['type'] == 'http'
    assert data['http_version'] == '1.1'
    assert data['scheme'] == 'http'
    assert data['method'] == 'GET'
    assert data['path'] == '/info'
    assert data['query_string'] == 'test=true'
    assert data['headers']['host'] == f'localhost:{port}'
    assert data['state']['global'] == 'test'
    assert 'http.response.pathsend' in data['extensions']


@pytest.mark.asyncio
@pytest.mark.skipif(bool(os.getenv('PGO_RUN')), reason='PGO build')
@pytest.mark.parametrize('runtime_mode', ['mt', 'st'])
async def test_scope_path_utf8_lossy(asgi_server, runtime_mode):
    async with asgi_server(runtime_mode, ws=False) as port:
        res = await punkreq.get(f'http://localhost:{port}/%c0')
        await res.read()

    assert res.status_code == 200
    data = await res.json()
    assert data['path'] == '/\ufffd'


@pytest.mark.asyncio
@pytest.mark.parametrize('runtime_mode', ['mt', 'st'])
async def test_body(asgi_server, runtime_mode):
    async with asgi_server(runtime_mode, ws=False) as port:
        res = await punkreq.post(f'http://localhost:{port}/echo', content='test')
        await res.read()

    assert res.status_code == 200
    assert await res.text() == 'test'


@pytest.mark.asyncio
@pytest.mark.parametrize('runtime_mode', ['mt', 'st'])
async def test_body_large(asgi_server, runtime_mode):
    data = ''.join([f'{idx}test'.zfill(8) for idx in range(0, 5000)])
    async with asgi_server(runtime_mode, ws=False) as port:
        res = await punkreq.post(f'http://localhost:{port}/echo', content=data)
        await res.read()

    assert res.status_code == 200
    assert await res.text() == data


@pytest.mark.asyncio
@pytest.mark.skipif(bool(os.getenv('PGO_RUN')), reason='PGO build')
@pytest.mark.parametrize('runtime_mode', ['mt', 'st'])
async def test_app_error(asgi_server, runtime_mode):
    async with asgi_server(runtime_mode, ws=False) as port:
        res = await punkreq.get(f'http://localhost:{port}/err_app')
        await res.read()

    assert res.status_code == 500


@pytest.mark.asyncio
@pytest.mark.skipif(bool(os.getenv('PGO_RUN')), reason='PGO build')
@pytest.mark.parametrize('runtime_mode', ['mt', 'st'])
async def test_protocol_error(asgi_server, runtime_mode):
    async with asgi_server(runtime_mode, ws=False) as port:
        res = await punkreq.get(f'http://localhost:{port}/err_proto/type')
        await res.read()
        assert res.status_code == 200
        assert await res.text() == 'Unsupported ASGI message'

        res = await punkreq.get(f'http://localhost:{port}/err_proto/flow')
        await res.read()
        assert res.status_code == 200
        assert await res.text() == 'msg1'


@pytest.mark.asyncio
@pytest.mark.parametrize('runtime_mode', ['mt', 'st'])
async def test_file(asgi_server, runtime_mode):
    async with asgi_server(runtime_mode, ws=False) as port:
        res = await punkreq.get(f'http://localhost:{port}/file')
        await res.read()

    assert res.status_code == 200
    assert res.headers['content-type'] == 'image/png'
    assert res.headers['content-length'] == '95'
