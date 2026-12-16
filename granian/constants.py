from enum import Enum


class StrEnum(str, Enum):  # noqa: UP042
    def __str__(self) -> str:
        return str(self.value)


class Interfaces(StrEnum):
    ASGI = 'asgi'
    ASGINL = 'asginl'
    RSGI = 'rsgi'
    WSGI = 'wsgi'


class HTTPModes(StrEnum):
    auto = 'auto'
    http1 = '1'
    http2 = '2'


class RuntimeModes(StrEnum):
    auto = 'auto'
    mt = 'mt'
    st = 'st'


class PyRuntimes(StrEnum):
    asyncio = 'asyncio'
    gevent = 'gevent'
    tonio = 'tonio'
    tonio_colored = 'tonio-colored'
    tonio_gen = 'tonio-gen'
    threading = 'threading'
    trio = 'trio'


class Loops(StrEnum):
    auto = 'auto'
    asyncio = 'asyncio'
    rloop = 'rloop'
    uvloop = 'uvloop'
    winloop = 'winloop'
    zuvloop = 'zuvloop'


class SSLProtocols(StrEnum):
    tls12 = 'tls1.2'
    tls13 = 'tls1.3'
