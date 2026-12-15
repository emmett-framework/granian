import asyncio

from granian.rsgi import WebsocketMessageType


clients = set()


def broadcast(message):
    tasks = []
    for tx in list(clients):
        tasks.append(asyncio.ensure_future(tx.write_bytes(message)))
    return asyncio.gather(*tasks, return_exceptions=True)


async def app(scope, protocol):
    rx, tx = await protocol.accept()
    clients.add(tx)

    try:
        while True:
            message = await rx.read()
            if message.kind == WebsocketMessageType.close:
                break
            await broadcast(message.data)

    finally:
        clients.remove(tx)
        protocol.close()
