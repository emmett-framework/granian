# /// script
# requires-python = '>=3.11'
# dependencies = ['matplotlib==3.11.2']
# ///

import json
from pathlib import Path

import matplotlib


matplotlib.use('Agg')

import matplotlib.pyplot as plt
from matplotlib.ticker import MultipleLocator


HERE = Path(__file__).parent
RESULTS = HERE / 'results'
CHARTS = HERE / 'charts'

PALETTE = {
    'Granian': '#4e6cb4',
    'Uvicorn': '#2f9e8f',
    'Gunicorn': '#e0882e',
    'Hypercorn': '#d1566c',
    'Uwsgi': '#7c5cbf',
    'asyncio': '#4e6cb4',
    'rloop': '#2f9e8f',
    'uvloop': '#e0882e',
    'zuvloop': '#d1566c',
}
FALLBACK = ['#7a6fc4', '#3f8fd6', '#c05f9e']

TEXT = '#1f2937'
MUTED = '#6b7280'
BACKGROUND = '#ffffff'

# Servers sharing a product name collapse to the variant leading on `get`.
COLLAPSE = {
    'Uvicorn H11': 'Uvicorn',
    'Uvicorn Httptools': 'Uvicorn',
    'Uvicorn Zttp': 'Uvicorn',
    'Gunicorn Gthread': 'Gunicorn',
    'Gunicorn Gevent': 'Gunicorn',
}

EVENT_LOOPS = ['asyncio', 'rloop', 'uvloop', 'zuvloop']


CHARTS_SPEC = {
    'vs_asgi_rps': {
        'source': 'vs.json',
        'section': 'vs_asgi',
        'title': 'ASGI',
        'unit': 'RPS',
        'get': 'get 10KB',
        'echo': 'echo 10KB (iter)',
        'reference': 'Uvicorn',
    },
    'vs_wsgi_rps': {
        'source': 'vs.json',
        'section': 'vs_wsgi',
        'title': 'WSGI',
        'unit': 'RPS',
        'get': 'get 10KB',
        'echo': 'echo 10KB (iter)',
        'reference': 'Gunicorn',
    },
    'vs_http2_rps': {
        'source': 'vs.json',
        'section': 'vs_http2',
        'title': 'HTTP/2',
        'unit': 'RPS',
        'get': 'get 10KB',
        'echo': 'echo 10KB (iter)',
        'reference': 'Uvicorn',
    },
    'vs_ws_throughput': {
        'source': 'vs_ws.json',
        'section': 'vs_ws',
        'title': 'Websockets',
        'unit': 'msg/s',
        'get': 'receive',
        'echo': 'combined',
        'reference': 'Uvicorn',
        'ws': 64,
        'pin': {'Granian': 'Granian Asgi'},
    },
    'asyncio_gil_rps': {
        'source': 'loops.json',
        'section': 'loops',
        'interface': 'asgi',
        'loops': EVENT_LOOPS,
        'title': 'ASGI event loops (GIL)',
        'unit': 'RPS',
        'get': 'get 10KB',
        'echo': 'echo 10KB (iter)',
        'reference': 'asyncio',
    },
    'asyncio_ft_rps': {
        'source': 'loops_ft.json',
        'section': 'loops',
        'interface': 'asgi',
        'loops': EVENT_LOOPS,
        'title': 'ASGI event loops (free-threaded)',
        'unit': 'RPS',
        'get': 'get 10KB',
        'echo': 'echo 10KB (iter)',
        'reference': 'asyncio',
    },
}


def split_key(key):
    for marker in (' get ', ' echo '):
        idx = key.find(marker)
        if idx != -1:
            server = key[:idx]
            for suffix in (' Asgi', ' Wsgi', ' Rsgi'):
                if server.endswith(suffix):
                    server = server[: -len(suffix)]
                    break
            return server, key[idx + 1 :]
    for suffix in (' Rsgi', ' Asgi', ' H11'):
        if key.endswith(suffix):
            return key[: -len(suffix)], key
    return key, key


def load_series(spec):
    with open(RESULTS / spec['source']) as f:
        data = json.load(f)

    if 'interface' in spec:
        interface_data = data['results'][spec['section']][spec['interface']]
        ordered = []
        for loop in spec['loops']:
            values = {}
            for slot in ('get', 'echo'):
                runs = interface_data[f'{loop} {spec[slot]}']
                c = max(runs, key=int)
                values[slot] = runs[c]['requests']['rps']
            ordered.append((loop, values))
        return ordered

    variants = {}
    ws = spec.get('ws')
    for key, runs in data['results'][spec['section']].items():
        server, test = split_key(key)
        product = COLLAPSE.get(server, server)
        inner = key if ws else server
        current = variants.setdefault(product, {}).setdefault(inner, {'get': 0, 'echo': 0})
        if ws:
            res = runs[str(ws)]
            current['get'] = res['throughput']['recv']
            current['echo'] = res['throughput']['sum']
        else:
            c = max(runs, key=int)
            slot = 'get' if test.startswith('get') else 'echo'
            current[slot] = runs[c]['requests']['rps']

    pin = spec.get('pin', {})
    series = {
        product: by_server[pin[product]]
        if product in pin
        else max(by_server.values(), key=lambda values: values['get'])
        for product, by_server in variants.items()
    }
    ordered = sorted(series.items(), key=lambda item: item[1]['get'], reverse=True)
    return ordered


def colors(servers):
    return [PALETTE.get(server) or FALLBACK[idx % len(FALLBACK)] for idx, server in enumerate(servers)]


def fmt_k(value):
    return f'{value / 1000:.1f}k'


def tick_step(max_ratio):
    if max_ratio <= 4:
        return 0.5
    if max_ratio <= 12:
        return 1
    return 5


def draw_vs_panels(spec, out):
    ordered = load_series(spec)
    servers = [name for name, _ in ordered]
    palette = colors(servers)
    ys = list(range(len(servers)))

    fig, axes = plt.subplots(1, 2, figsize=(16, 4.4))
    fig.patch.set_facecolor(BACKGROUND)

    reference = dict(ordered)[spec['reference']]
    for ax, slot, label in zip(axes, ('get', 'echo'), (spec['get'], spec['echo']), strict=True):
        ax.set_facecolor(BACKGROUND)

        values = [series[slot] for _, series in ordered]
        ratios = [value / reference[slot] for value in values]
        max_ratio = max(ratios)

        ax.barh(ys, ratios, 0.68, color=palette)
        ax.set_yticks(ys, servers)
        ax.set_xlim(0, max_ratio * 1.1)
        ax.set_ylim(-0.45, len(servers) - 0.45)
        ax.invert_yaxis()

        ax.axvline(1, color=MUTED, linestyle='--', linewidth=1.2)
        ax.set_axisbelow(True)

        step = tick_step(max_ratio)
        ax.xaxis.set_major_locator(MultipleLocator(step))
        ax.xaxis.set_major_formatter(lambda v, _: f'{v:g}x')
        ax.tick_params(axis='x', length=0, labelsize=11, labelcolor=MUTED)
        ax.tick_params(axis='y', length=0, labelsize=14, labelcolor=TEXT)

        for y, ratio, value in zip(ys, ratios, values, strict=True):
            ax.text(ratio + max_ratio * 0.015, y, fmt_k(value), va='center', ha='left', fontsize=13, color=TEXT)

        ax.set_title(label, fontsize=15, fontweight='bold', pad=8, color=TEXT)
        for spine in ax.spines.values():
            spine.set_visible(False)

    fig.suptitle(f'{spec["title"]} · {spec["unit"]}', fontsize=17, color=TEXT, y=0.96)
    fig.subplots_adjust(left=0.075, right=0.985, top=0.8, bottom=0.12, wspace=0.18)
    fig.savefig(out, dpi=150, facecolor=BACKGROUND)
    plt.close(fig)


def run():
    CHARTS.mkdir(parents=True, exist_ok=True)
    for name, spec in CHARTS_SPEC.items():
        draw_vs_panels(spec, CHARTS / f'{name}.png')


if __name__ == '__main__':
    run()
