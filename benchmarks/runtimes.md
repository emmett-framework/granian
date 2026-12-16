# Granian benchmarks



## Python runtimes

Run at: Wed 16 Dec 2026, 02:31    
Environment: AMD Ryzen 7 5700X @ Gentoo Linux 6.18.65 (CPUs: 16)    
Python version: 3.14    
Granian version: 3.0.0

Comparison between the Python runtimes supported by Granian.

Same methodology of the main benchmarks applies, except the AsyncIO runtime is run with `--loop asyncio`.

The *get* benchmark consists of an HTTP GET request returning a 10KB plain-text response (the response is a single static byte string).

The *echo* benchmark consists of an HTTP POST request with a 10KB plain-text body, which will be *streamed* back (the iteration happens in chunks with a dimension depending on the underlying protocol).

The *io* benchmark consists of an HTTP GET request waiting 10ms before returning a 10 bytes plain-text response.

### GIL

#### ASGI

| Request | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| ASGI asyncio get 10KB (c128) | 934428 | 93419 | 1.369ms | 2.351ms |
| ASGI asyncio echo 10KB (iter) (c128) | 323621 | 32366 | 3.953ms | 5.639ms |
| ASGI asyncio io 10ms (c960) | 625635 | 62600 | 15.33ms | 24.006ms |
| ASGI trio get 10KB (c128) | 588617 | 58849 | 2.173ms | 4.005ms |
| ASGI trio echo 10KB (iter) (c128) | 183128 | 18319 | 6.986ms | 9.639ms |
| ASGI trio io 10ms (c960) | 307209 | 30785 | 31.201ms | 43.639ms |


#### RSGI

| Request | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| RSGI asyncio get 10KB (c128) | 782500 | 78230 | 1.635ms | 2.459ms |
| RSGI asyncio echo 10KB (iter) (c128) | 184874 | 18495 | 6.921ms | 10.112ms |
| RSGI asyncio io 10ms (c960) | 539177 | 53967 | 17.781ms | 24.051ms |
| RSGI trio get 10KB (c128) | 485360 | 48536 | 2.635ms | 3.812ms |
| RSGI trio echo 10KB (iter) (c128) | 107817 | 10792 | 11.863ms | 16.165ms |
| RSGI trio io 10ms (c960) | 250243 | 25090 | 38.26ms | 48.55ms |


#### WSGI

| Request | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| WSGI threading get 10KB (c128) | 654468 | 65437 | 1.954ms | 9.66ms |
| WSGI threading echo 10KB (iter) (c128) | 318310 | 31833 | 4.018ms | 15.376ms |
| WSGI threading io 10ms (c960) | 402074 | 40265 | 23.836ms | 60.576ms |
| WSGI gevent get 10KB (c128) | 514448 | 51443 | 2.487ms | 3.367ms |
| WSGI gevent echo 10KB (iter) (c128) | 292199 | 29224 | 4.378ms | 6.616ms |
| WSGI gevent io 10ms (c960) | 408508 | 40913 | 23.463ms | 31.89ms |


#### RSGI and WSGI on threads

Comparison between synchronous RSGI and WSGI applications on the threading runtime.

| Request | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| RSGI threading get 10KB (c128) | 1307436 | 130688 | 0.978ms | 5.898ms |
| RSGI threading echo 10KB (iter) (c128) | 120332 | 12042 | 10.629ms | 11.685ms |
| RSGI threading io 10ms (c960) | 704277 | 70432 | 13.617ms | 23.321ms |
| WSGI threading get 10KB (c128) | 654468 | 65437 | 1.954ms | 9.66ms |
| WSGI threading echo 10KB (iter) (c128) | 318310 | 31833 | 4.018ms | 15.376ms |
| WSGI threading io 10ms (c960) | 402074 | 40265 | 23.836ms | 60.576ms |


### Free-threaded

The AsyncIO runtime is run with `--workers 2`.    
The tonio runtime is run with `--runtime-threads 4` and `--py-runtime-threads 2`.

#### ASGI

| Request | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| ASGI asyncio get 10KB (c128) | 1769995 | 176922 | 0.722ms | 1.068ms |
| ASGI asyncio echo 10KB (iter) (c128) | 800540 | 80048 | 1.597ms | 3.288ms |
| ASGI asyncio io 10ms (c960) | 859240 | 85958 | 11.162ms | 12.567ms |
| ASGI tonio get 10KB (c128) | 2430898 | 242949 | 0.525ms | 0.835ms |
| ASGI tonio echo 10KB (iter) (c128) | 1185278 | 118492 | 1.078ms | 1.549ms |
| ASGI tonio io 10ms (c960) | 841912 | 84224 | 11.391ms | 12.063ms |


#### RSGI

| Request | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| RSGI asyncio get 10KB (c128) | 2568981 | 256769 | 0.497ms | 0.873ms |
| RSGI asyncio echo 10KB (iter) (c128) | 693447 | 69335 | 1.844ms | 3.109ms |
| RSGI asyncio io 10ms (c960) | 847198 | 84754 | 11.32ms | 12.871ms |
| RSGI tonio-colored get 10KB (c128) | 3365768 | 336442 | 0.379ms | 0.59ms |
| RSGI tonio-colored echo 10KB (iter) (c128) | 932885 | 93266 | 1.371ms | 2.054ms |
| RSGI tonio-colored io 10ms (c960) | 897526 | 89762 | 10.686ms | 11.484ms |
| RSGI tonio-gen get 10KB (c128) | 3651935 | 365072 | 0.35ms | 0.565ms |
| RSGI tonio-gen echo 10KB (iter) (c128) | 871354 | 87118 | 1.467ms | 2.06ms |
| RSGI tonio-gen io 10ms (c960) | 900460 | 90060 | 10.652ms | 10.844ms |

