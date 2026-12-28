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


class SSLCipherSuites(StrEnum):
    tls13_aes_256_gcm_sha384 = 'TLS13_AES_256_GCM_SHA384'
    tls13_aes_128_gcm_sha256 = 'TLS13_AES_128_GCM_SHA256'
    tls13_chacha20_poly1305_sha256 = 'TLS13_CHACHA20_POLY1305_SHA256'
    tls12_ecdhe_ecdsa_with_aes_256_gcm_sha384 = 'TLS_ECDHE_ECDSA_WITH_AES_256_GCM_SHA384'
    tls12_ecdhe_ecdsa_with_aes_128_gcm_sha256 = 'TLS_ECDHE_ECDSA_WITH_AES_128_GCM_SHA256'
    tls12_ecdhe_ecdsa_with_chacha20_poly1305_sha256 = 'TLS_ECDHE_ECDSA_WITH_CHACHA20_POLY1305_SHA256'
    tls12_ecdhe_rsa_with_aes_256_gcm_sha384 = 'TLS_ECDHE_RSA_WITH_AES_256_GCM_SHA384'
    tls12_ecdhe_rsa_with_aes_128_gcm_sha256 = 'TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256'
    tls12_ecdhe_rsa_with_chacha20_poly1305_sha256 = 'TLS_ECDHE_RSA_WITH_CHACHA20_POLY1305_SHA256'

    @property
    def is_tls13(self) -> bool:
        return self.value.startswith('TLS13_')
