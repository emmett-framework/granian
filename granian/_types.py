class WebsocketMessage:
    kind: int
    data: bytes | str


SSLCtx = tuple[bool, str | None, str | None, str | None, str, list[str] | None, str | None, list[str], bool]
