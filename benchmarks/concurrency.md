# Granian benchmarks



## Concurrency

Run at: Mon 28 Dec 2026, 20:45    
Environment: AMD Ryzen 7 5700X @ Gentoo Linux 6.18.65 (CPUs: 16)    
Python version: 3.14    
Granian version: 3.0.0    

Same methodology of the main benchmarks applies.

The benchmark consists of an HTTP GET request returning a 1KB plain-text response (the response is a single static byte string).

### Workers

#### GIL

| Interface | Workers | Concurrency | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- | --- | --- |
| ASGI | 1 | 128 | 1615545 | 161515 | 0.791ms | 1.168ms |
| ASGI | 2 | 256 | 2611305 | 260943 | 0.979ms | 1.512ms |
| ASGI | 4 | 512 | 3527117 | 352534 | 1.45ms | 2.342ms |
| RSGI | 1 | 128 | 2702423 | 270096 | 0.473ms | 0.741ms |
| RSGI | 2 | 256 | 3820898 | 381922 | 0.669ms | 1.089ms |
| RSGI | 4 | 512 | 3544796 | 354315 | 1.443ms | 2.066ms |
| WSGI | 1 | 128 | 2848505 | 284688 | 0.449ms | 0.746ms |
| WSGI | 2 | 256 | 3957734 | 395409 | 0.646ms | 1.092ms |
| WSGI | 4 | 512 | 3593927 | 359221 | 1.423ms | 1.879ms |


#### Free-threaded

| Interface | Workers | Concurrency | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- | --- | --- |
| ASGI | 1 | 128 | 2439278 | 243764 | 0.524ms | 0.977ms |
| ASGI | 2 | 256 | 2769376 | 276756 | 0.923ms | 1.482ms |
| ASGI | 4 | 512 | 3428752 | 342649 | 1.492ms | 3.047ms |
| RSGI | 1 | 128 | 2834828 | 283315 | 0.451ms | 0.767ms |
| RSGI | 2 | 256 | 3548270 | 354664 | 0.721ms | 1.108ms |
| RSGI | 4 | 512 | 3567763 | 356608 | 1.434ms | 2.182ms |
| WSGI | 1 | 128 | 2844886 | 284320 | 0.449ms | 0.779ms |
| WSGI | 2 | 256 | 3844845 | 384271 | 0.665ms | 1.114ms |
| WSGI | 4 | 512 | 3545820 | 354393 | 1.443ms | 1.943ms |


### Runtime threads

#### GIL

| Interface | Mode | Threads | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- | --- | --- |
| ASGI | ST | 1 | 1424790 | 142443 | 1.796ms | 2.689ms |
| ASGI | MT | 1 | 1448775 | 144812 | 1.766ms | 2.488ms |
| ASGI | ST | 2 | 1308309 | 130780 | 1.956ms | 4.124ms |
| ASGI | MT | 2 | 1687327 | 168684 | 1.516ms | 2.172ms |
| RSGI | ST | 1 | 1468234 | 146769 | 1.743ms | 2.348ms |
| RSGI | MT | 1 | 1484366 | 148380 | 1.723ms | 2.344ms |
| RSGI | ST | 2 | 2125486 | 212440 | 1.203ms | 1.976ms |
| RSGI | MT | 2 | 2800493 | 279894 | 0.913ms | 1.397ms |
| WSGI | ST | 1 | 1468078 | 146739 | 1.743ms | 2.32ms |
| WSGI | MT | 1 | 1485774 | 148500 | 1.722ms | 2.315ms |
| WSGI | ST | 2 | 2335379 | 233374 | 1.095ms | 2.676ms |
| WSGI | MT | 2 | 2883033 | 288089 | 0.887ms | 1.49ms |

#### Free-threaded

Tests are run with `--py-runtime tonio` and `--runtime-mode mt`, combining different numbers of runtime threads and Python runtime threads (`--py-runtime-threads`).

| Interface | Threads | Python threads | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- | --- | --- |
| ASGI | 2 | 2 | 2454323 | 245283 | 1.042ms | 1.584ms |
| ASGI | 2 | 4 | 2348404 | 234652 | 1.089ms | 1.547ms |
| ASGI | 4 | 4 | 2205949 | 220403 | 1.159ms | 1.66ms |
| ASGI | 4 | 6 | 2156356 | 215510 | 1.186ms | 1.629ms |
| ASGI | 6 | 6 | 1891544 | 189072 | 1.352ms | 1.698ms |
| RSGI | 2 | 2 | 2862110 | 286057 | 0.894ms | 1.396ms |
| RSGI | 2 | 4 | 2790069 | 278853 | 0.917ms | 1.366ms |
| RSGI | 4 | 4 | 3489451 | 348783 | 0.733ms | 1.164ms |
| RSGI | 4 | 6 | 3542079 | 354042 | 0.722ms | 1.163ms |
| RSGI | 6 | 6 | 3213128 | 321117 | 0.796ms | 1.294ms |
