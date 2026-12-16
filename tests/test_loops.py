import asyncio

import pytest

from granian._loops import close_active_loop, loops


@pytest.mark.parametrize(
    ('available', 'expected'),
    (
        (('asyncio', 'rloop', 'uvloop', 'winloop', 'zuvloop'), 'rloop'),
        (('asyncio', 'uvloop', 'winloop', 'zuvloop'), 'uvloop'),
        (('asyncio', 'winloop', 'zuvloop'), 'winloop'),
        (('asyncio', 'zuvloop'), 'zuvloop'),
        (('asyncio',), 'asyncio'),
    ),
)
def test_auto_priority(monkeypatch, available, expected):
    builders = {key: ((lambda key=key: key), {}) for key in available}
    monkeypatch.setattr(loops, '_data', {'auto': loops._data['auto'], **builders})
    assert loops.get('auto') == expected


def test_zuvloop():
    pytest.importorskip('zuvloop')
    loop = loops.get('zuvloop')
    try:
        assert type(loop).__module__.startswith('zuvloop')
        assert asyncio.get_event_loop() is loop
    finally:
        asyncio.set_event_loop(None)
        close_active_loop(loop)
