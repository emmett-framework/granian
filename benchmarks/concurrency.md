# Granian benchmarks



## Concurrency

Run at: Wed 16 Dec 2026, 02:09    
Environment: AMD Ryzen 7 5700X @ Gentoo Linux 6.18.65 (CPUs: 16)    
Python version: 3.14    
Granian version: 3.0.0    

Same methodology of the main benchmarks applies.

The benchmark consists of an HTTP GET request returning a 1KB plain-text response (the response is a single static byte string).

### Workers

#### GIL

| Interface | Workers | Concurrency | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- | --- | --- |
| ASGI | 1 | 128 | 1612855 | 161236 | 0.793ms | 1.169ms |
| ASGI | 2 | 256 | 2556408 | 255522 | 1.0ms | 1.481ms |
| ASGI | 4 | 512 | 3528142 | 352624 | 1.45ms | 2.361ms |
| RSGI | 1 | 128 | 2733573 | 273189 | 0.467ms | 0.714ms |
| RSGI | 2 | 256 | 3768957 | 376689 | 0.678ms | 1.106ms |
| RSGI | 4 | 512 | 3546837 | 354488 | 1.442ms | 2.067ms |
| WSGI | 1 | 128 | 2746416 | 274462 | 0.465ms | 0.893ms |
| WSGI | 2 | 256 | 3486320 | 348454 | 0.733ms | 1.294ms |
| WSGI | 4 | 512 | 3503388 | 350112 | 1.46ms | 1.982ms |


#### Free-threaded

| Interface | Workers | Concurrency | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- | --- | --- |
| ASGI | 1 | 128 | 2378839 | 237726 | 0.537ms | 1.039ms |
| ASGI | 2 | 256 | 2725549 | 272383 | 0.938ms | 1.398ms |
| ASGI | 4 | 512 | 3428154 | 342614 | 1.492ms | 2.999ms |
| RSGI | 1 | 128 | 2733770 | 273219 | 0.467ms | 0.769ms |
| RSGI | 2 | 256 | 3483755 | 348202 | 0.734ms | 1.145ms |
| RSGI | 4 | 512 | 3548744 | 354687 | 1.442ms | 2.189ms |
| WSGI | 1 | 128 | 2510162 | 250844 | 0.509ms | 0.64ms |
| WSGI | 2 | 256 | 3550963 | 354925 | 0.72ms | 1.363ms |
| WSGI | 4 | 512 | 3453049 | 345097 | 1.482ms | 2.015ms |


### Runtime threads

#### GIL

| Interface | Mode | Threads | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- | --- | --- |
| ASGI | ST | 1 | 1370830 | 137047 | 1.866ms | 2.649ms |
| ASGI | MT | 1 | 1429575 | 142897 | 1.79ms | 2.608ms |
| ASGI | ST | 2 | 1192285 | 119192 | 2.146ms | 4.348ms |
| ASGI | MT | 2 | 1606503 | 160577 | 1.592ms | 2.214ms |
| ASGI | ST | 4 | 1153508 | 115306 | 2.218ms | 4.615ms |
| ASGI | MT | 4 | 1454382 | 145387 | 1.759ms | 2.338ms |
| RSGI | ST | 1 | 1426784 | 142625 | 1.793ms | 2.465ms |
| RSGI | MT | 1 | 1515971 | 151548 | 1.688ms | 2.317ms |
| RSGI | ST | 2 | 1849132 | 184862 | 1.383ms | 2.216ms |
| RSGI | MT | 2 | 2679656 | 267808 | 0.954ms | 1.481ms |
| RSGI | ST | 4 | 1442497 | 144228 | 1.773ms | 2.878ms |
| RSGI | MT | 4 | 2594222 | 259222 | 0.986ms | 1.455ms |
| WSGI | ST | 1 | 1429253 | 142889 | 1.79ms | 2.444ms |
| WSGI | MT | 1 | 1452209 | 145184 | 1.762ms | 2.355ms |
| WSGI | ST | 2 | 1831110 | 183053 | 1.397ms | 5.704ms |
| WSGI | MT | 2 | 2754991 | 275315 | 0.928ms | 1.757ms |
| WSGI | ST | 4 | 1424547 | 142422 | 1.795ms | 13.389ms |
| WSGI | MT | 4 | 2647737 | 264642 | 0.966ms | 1.795ms |

#### Free-threaded

Tests are run with `--py-runtime tonio` and `--runtime-mode mt`, combining different numbers of runtime threads and Python runtime threads (`--py-runtime-threads`).

| Interface | Threads | Python threads | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- | --- | --- |
| ASGI | 1 | 2 | 1448331 | 144787 | 1.766ms | 2.328ms |
| ASGI | 1 | 4 | 1422983 | 142252 | 1.798ms | 2.47ms |
| ASGI | 2 | 2 | 2548547 | 254712 | 1.004ms | 1.522ms |
| ASGI | 2 | 4 | 2288854 | 228695 | 1.117ms | 1.595ms |
| ASGI | 2 | 6 | 2258449 | 225687 | 1.132ms | 1.58ms |
| ASGI | 4 | 4 | 2202203 | 220056 | 1.161ms | 1.601ms |
| ASGI | 4 | 6 | 2150203 | 214858 | 1.189ms | 1.595ms |
| RSGI | 1 | 2 | 1460851 | 146037 | 1.751ms | 2.381ms |
| RSGI | 1 | 4 | 1469545 | 146907 | 1.741ms | 2.347ms |
| RSGI | 2 | 2 | 2798448 | 279653 | 0.914ms | 1.39ms |
| RSGI | 2 | 4 | 2702250 | 270023 | 0.946ms | 1.447ms |
| RSGI | 2 | 6 | 2626097 | 262381 | 0.974ms | 1.481ms |
| RSGI | 4 | 4 | 3530246 | 352804 | 0.724ms | 1.14ms |
| RSGI | 4 | 6 | 3579010 | 357725 | 0.714ms | 1.118ms |
