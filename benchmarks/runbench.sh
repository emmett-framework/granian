#!/usr/bin/env bash

rm -rf ./benchmarks/.envs
rm -rf ./target
mkdir -p ./benchmarks/.envs

uv venv -p 3.14 ./benchmarks/.envs/.venv314
uv venv -p 3.14t ./benchmarks/.envs/.venv314t

uv sync --group build

uv run maturin build --release --features jemalloc --interpreter ./benchmarks/.envs/.venv314/bin/python
uv run maturin build --release --features mimalloc --interpreter ./benchmarks/.envs/.venv314t/bin/python

VIRTUAL_ENV=$(pwd)/benchmarks/.envs/.venv314 uv pip install $(ls target/wheels/granian-*-cp314-cp314-*.whl)
VIRTUAL_ENV=$(pwd)/benchmarks/.envs/.venv314t uv pip install $(ls target/wheels/granian-*-cp314-cp314t-*.whl)

VIRTUAL_ENV=$(pwd)/benchmarks/.envs/.venv314 uv pip install -r ./benchmarks/envs/common.txt
VIRTUAL_ENV=$(pwd)/benchmarks/.envs/.venv314t uv pip install -r ./benchmarks/envs/common.txt
VIRTUAL_ENV=$(pwd)/benchmarks/.envs/.venv314 uv pip install -r ./benchmarks/envs/asgi.txt
VIRTUAL_ENV=$(pwd)/benchmarks/.envs/.venv314 uv pip install -r ./benchmarks/envs/wsgi.txt
VIRTUAL_ENV=$(pwd)/benchmarks/.envs/.venv314 uv pip install -r ./benchmarks/envs/runtimes.txt
VIRTUAL_ENV=$(pwd)/benchmarks/.envs/.venv314t uv pip install -r ./benchmarks/envs/runtimes_ft.txt

cd ./benchmarks

# base bench
BENCHMARK_EXC_PREFIX=$(pwd)/.envs/.venv314/bin ./.envs/.venv314/bin/python benchmarks.py
mv ./results/data.json ./results/base.json

# vs bench
BENCHMARK_EXC_PREFIX=$(pwd)/.envs/.venv314/bin ./.envs/.venv314/bin/python benchmarks.py vs
mv ./results/data.json ./results/vs.json

# ws
BENCHMARK_EXC_PREFIX=$(pwd)/.envs/.venv314/bin ./.envs/.venv314/bin/python benchmarks.py vs_ws
mv ./results/data.json ./results/vs_ws.json

# loops
BENCHMARK_EXC_PREFIX=$(pwd)/.envs/.venv314/bin ./.envs/.venv314/bin/python benchmarks.py loops
mv ./results/data.json ./results/loops.json
BENCHMARK_EXC_PREFIX=$(pwd)/.envs/.venv314t/bin ./.envs/.venv314t/bin/python benchmarks.py loops
mv ./results/data.json ./results/loops_ft.json

# concurrency
BENCHMARK_EXC_PREFIX=$(pwd)/.envs/.venv314/bin ./.envs/.venv314/bin/python benchmarks.py concurrency
mv ./results/data.json ./results/concurrency.json
BENCHMARK_EXC_PREFIX=$(pwd)/.envs/.venv314t/bin ./.envs/.venv314t/bin/python benchmarks.py concurrency_p concurrency_tonio
mv ./results/data.json ./results/concurrency_ft.json

# runtimes
BENCHMARK_EXC_PREFIX=$(pwd)/.envs/.venv314/bin ./.envs/.venv314/bin/python benchmarks.py runtimes_gil
mv ./results/data.json ./results/runtimes.json
BENCHMARK_EXC_PREFIX=$(pwd)/.envs/.venv314t/bin ./.envs/.venv314t/bin/python benchmarks.py runtimes_ft
mv ./results/data.json ./results/runtimes_ft.json
