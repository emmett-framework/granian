import pytest
from punkreq import asyncio as punkreq


@pytest.mark.asyncio
@pytest.mark.parametrize('server_static_files', ['asgi', 'rsgi', 'wsgi'], indirect=True)
@pytest.mark.parametrize('runtime_mode', ['mt', 'st'])
@pytest.mark.parametrize('file_name', ['media.png', 'こんにちは.png'])
async def test_static_files(server_static_files, runtime_mode, file_name):
    async with server_static_files(runtime_mode, ws=False) as port:
        res = await punkreq.get(f'http://localhost:{port}/static/{file_name}')
        await res.read()

    assert res.status_code == 200
    assert res.headers.get('content-type') == 'image/png'
    assert res.headers.get('cache-control')


@pytest.mark.asyncio
@pytest.mark.parametrize('server_static_files', ['asgi', 'rsgi', 'wsgi'], indirect=True)
@pytest.mark.parametrize('runtime_mode', ['mt', 'st'])
async def test_static_files_notfound(server_static_files, runtime_mode):
    async with server_static_files(runtime_mode, ws=False) as port:
        res = await punkreq.get(f'http://localhost:{port}/static/missing.png')
        await res.read()

    assert res.status_code == 404


@pytest.mark.asyncio
@pytest.mark.parametrize('server_static_files', ['asgi', 'rsgi', 'wsgi'], indirect=True)
@pytest.mark.parametrize('runtime_mode', ['mt', 'st'])
async def test_static_files_dir_no_rewrite(server_static_files, runtime_mode):
    async with server_static_files(runtime_mode, ws=False) as port:
        res = await punkreq.get(f'http://localhost:{port}/static/empty')
        await res.read()

    assert res.status_code == 404


@pytest.mark.asyncio
@pytest.mark.parametrize('server_static_files', ['asgi', 'rsgi', 'wsgi'], indirect=True)
@pytest.mark.parametrize('runtime_mode', ['mt', 'st'])
async def test_static_files_outsidemount(server_static_files, runtime_mode):
    async with server_static_files(runtime_mode, ws=False) as port:
        res = await punkreq.get(f'http://localhost:{port}/static/../conftest.py')
        await res.read()

    assert res.status_code == 404


@pytest.mark.asyncio
@pytest.mark.parametrize('server_static_files', ['asgi', 'rsgi', 'wsgi'], indirect=True)
@pytest.mark.parametrize('runtime_mode', ['mt', 'st'])
async def test_static_files_approute(server_static_files, runtime_mode):
    async with server_static_files(runtime_mode, ws=False) as port:
        res = await punkreq.get(f'http://localhost:{port}/info')
        await res.read()

    assert res.status_code == 200


@pytest.mark.asyncio
@pytest.mark.parametrize('server_static_files', ['asgi', 'rsgi', 'wsgi'], indirect=True)
@pytest.mark.parametrize('runtime_mode', ['mt', 'st'])
async def test_static_files_rewrite_index(server_static_files, runtime_mode):
    async with server_static_files(runtime_mode, ws=False, static_rewrite=True) as port:
        res = await punkreq.get(f'http://localhost:{port}/static/file_rewrite')
        await res.read()

    assert res.status_code == 200


@pytest.mark.asyncio
@pytest.mark.parametrize('server_static_files', ['asgi', 'rsgi', 'wsgi'], indirect=True)
@pytest.mark.parametrize('runtime_mode', ['mt', 'st'])
async def test_static_files_rewrite_notfound(server_static_files, runtime_mode):
    async with server_static_files(runtime_mode, ws=False, static_rewrite=True) as port:
        res = await punkreq.get(f'http://localhost:{port}/static/empty')
        await res.read()

    assert res.status_code == 404


@pytest.mark.asyncio
@pytest.mark.parametrize('server_static_files', ['asgi', 'rsgi', 'wsgi'], indirect=True)
@pytest.mark.parametrize('runtime_mode', ['mt', 'st'])
async def test_static_files_multi(server_static_files, runtime_mode):
    async with server_static_files(
        runtime_mode, ws=False, static_mount=[('/static', 'static'), ('/other', 'tls')]
    ) as port:
        res1 = await punkreq.get(f'http://localhost:{port}/static/media.png')
        await res1.read()
        res2 = await punkreq.get(f'http://localhost:{port}/other/cert.pem')
        await res2.read()

    assert res1.status_code == 200
    assert res2.status_code == 200
    assert res1.headers.get('content-type') == 'image/png'
    assert res2.headers.get('content-type') == 'application/x-x509-ca-cert'
