#!/usr/bin/env bash

uv run charts.py

noir -v "benv=$BENV" \
    -c data:results/base.json \
    templates/main.md > README.md

noir -v "benv=$BENV" \
    -c data:results/vs.json \
    -c wsdata:results/vs_ws.json \
    templates/vs.md > vs.md

noir -v "benv=$BENV" \
    -c data:results/loops.json \
    -c dataft:results/loops_ft.json \
    templates/asyncio.md > asyncio.md

noir -v "benv=$BENV" \
    -c data:results/concurrency.json \
    -c dataft:results/concurrency_ft.json \
    templates/concurrency.md > concurrency.md

noir -v "benv=$BENV" \
    -c data:results/runtimes.json \
    -c dataft:results/runtimes_ft.json \
    templates/runtimes.md > runtimes.md
