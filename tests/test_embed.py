import asyncio

import pytest
from punkreq import asyncio as punkreq

from granian._granian import BUILD_GIL
from granian.server.embed.asyncio import Server as EmbeddedGranian


async def app(scope, protocol):
    protocol.write_str(200, [], 'hello')


@pytest.fixture(scope='function')
def loop():
    return asyncio.new_event_loop()


@pytest.fixture(scope='function')
def embed_server(server_port):
    return EmbeddedGranian(app, port=server_port)


@pytest.mark.skipif(not BUILD_GIL, reason='free-threaded Python')
def test_embed_server(loop, server_port, embed_server):
    data = {}

    async def client():
        await asyncio.sleep(1.5)

        try:
            data['res'] = await punkreq.get(f'http://localhost:{server_port}')
            data['text'] = await data['res'].text()
        finally:
            embed_server.stop()

    server_task = loop.create_task(embed_server.serve())
    loop.run_until_complete(client())

    assert data['res'].status_code == 200
    assert data['text'] == 'hello'

    loop.run_until_complete(server_task)
