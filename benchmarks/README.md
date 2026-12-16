# Granian benchmarks



Run at: Wed 16 Dec 2026, 01:13    
Environment: AMD Ryzen 7 5700X @ Gentoo Linux 6.18.65 (CPUs: 16)    
Python version: 3.14    
Granian version: 3.0.0

### Methodology

Unless otherwise specified in the specific benchmark section, Granian is run:

- Using default configuration, thus:
  - 1 worker
  - `auto` runtime mode
- With `--runtime-threads 2`
- With `--http 1` flag
- With `--no-ws` flag
- With `uvloop` event-loop on async protocols

Tests are peformed using `oha` utility, with the concurrency specified in the specific test. The test run for 10 seconds, preceeded by a *primer* run at concurrency 8 for 4 seconds, and a *warmup* run at the maximum configured concurrency for the test for 3 seconds.

## RSGI response types

RSGI plain text response comparison using protocol `response_str` and `response_bytes`.

| Type | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| bytes 10B (c64) | 2639967 | 263830 | 0.242ms | 0.396ms |
| str 10B (c64) | 2576373 | 257511 | 0.248ms | 0.401ms |
| bytes 100KB (c64) | 1086060 | 108554 | 0.588ms | 0.907ms |
| str 100KB (c64) | 1070882 | 107027 | 0.596ms | 0.938ms |


## Interfaces

Comparison between Granian application protocols using plain text responses.

The 1KB GET and POST tests are run with `--blocking-threads 1`.

| Request | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| RSGI get 1KB (c128) | 2669152 | 266757 | 0.479ms | 0.751ms |
| RSGI echo 1KB (c128) | 1720703 | 172031 | 0.743ms | 1.093ms |
| RSGI echo 100KB (iter) (c64) | 255824 | 25585 | 2.499ms | 4.516ms |
| ASGI get 1KB (c128) | 1592670 | 159223 | 0.803ms | 1.163ms |
| ASGI echo 1KB (c128) | 1086684 | 108631 | 1.177ms | 1.712ms |
| ASGI echo 100KB (iter) (c64) | 151463 | 15146 | 4.221ms | 12.261ms |
| WSGI get 1KB (c64) | 2787755 | 278594 | 0.229ms | 0.443ms |
| WSGI echo 1KB (c64) | 2491683 | 249050 | 0.256ms | 0.471ms |
| WSGI echo 100KB (iter) (c64) | 93592 | 9364 | 6.833ms | 13.153ms |


## HTTP/2

Comparison between Granian HTTP versions on RSGI using plain text responses.

HTTP/2 tests are run with `--http 2`.

| Request | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| HTTP/1 get 1KB (c128) | 2708846 | 270714 | 0.472ms | 0.731ms |
| HTTP/1 echo 1KB (c128) | 1703190 | 170270 | 0.751ms | 1.152ms |
| HTTP/2 get 1KB (c128) | 2422262 | 242048 | 2.112ms | 3.327ms |
| HTTP/2 echo 1KB (c128) | 1647819 | 164719 | 3.105ms | 4.946ms |


## File responses

Comparison between Granian application protocols using ~50KB JPEG image.    
WSGI is not part of the benchmark since the protocol doesn't implement anything different from returning the file's contents directly.

Tests are run with `--runtime-blocking-threads 1`.

| Request | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| RSGI (c128) | 937685 | 93753 | 1.364ms | 1.857ms |
| ASGI (c128) | 419077 | 41909 | 3.052ms | 4.31ms |
| ASGI pathsend (c128) | 925220 | 92503 | 1.382ms | 1.923ms |


### Other benchmarks

- [Concurrency benchmarks](./concurrency.md)
- [Versus 3rd party servers](./vs.md)
- [AsyncIO-specific benchmarks](./asyncio.md)
- [Python runtimes](./runtimes.md)
