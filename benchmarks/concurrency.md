# Granian benchmarks



## Concurrency

Run at: Wed 16 Dec 2026, 16:44    
Environment: AMD Ryzen 7 5700X @ Gentoo Linux 6.18.65 (CPUs: 16)    
Python version: 3.14    
Granian version: 3.0.0    

Same methodology of the main benchmarks applies.

The benchmark consists of an HTTP GET request returning a 1KB plain-text response (the response is a single static byte string).

### Workers

#### GIL

| Interface | Workers | Concurrency | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- | --- | --- |
| ASGI | 1 | 128 | 1615801 | 161534 | 0.791ms | 1.16ms |
| ASGI | 2 | 256 | 2584102 | 258200 | 0.989ms | 1.459ms |
| ASGI | 4 | 512 | 3484805 | 348255 | 1.468ms | 2.369ms |
| RSGI | 1 | 128 | 2724698 | 272328 | 0.469ms | 0.726ms |
| RSGI | 2 | 256 | 3782079 | 378036 | 0.676ms | 1.073ms |
| RSGI | 4 | 512 | 3548685 | 354622 | 1.442ms | 2.086ms |
| WSGI | 1 | 128 | 2810073 | 280819 | 0.455ms | 0.902ms |
| WSGI | 2 | 256 | 3522266 | 352042 | 0.726ms | 1.359ms |
| WSGI | 4 | 512 | 3501854 | 350011 | 1.461ms | 1.975ms |


#### Free-threaded

| Interface | Workers | Concurrency | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- | --- | --- |
| ASGI | 1 | 128 | 2438616 | 243712 | 0.524ms | 0.888ms |
| ASGI | 2 | 256 | 2702679 | 270113 | 0.946ms | 1.406ms |
| ASGI | 4 | 512 | 3407841 | 340585 | 1.501ms | 2.951ms |
| RSGI | 1 | 128 | 2817516 | 281618 | 0.454ms | 0.769ms |
| RSGI | 2 | 256 | 3491936 | 349034 | 0.732ms | 1.16ms |
| RSGI | 4 | 512 | 3563816 | 356224 | 1.435ms | 2.187ms |
| WSGI | 1 | 128 | 2421831 | 242041 | 0.528ms | 0.629ms |
| WSGI | 2 | 256 | 3616188 | 361484 | 0.707ms | 1.424ms |
| WSGI | 4 | 512 | 3480404 | 347849 | 1.47ms | 2.041ms |


### Runtime threads

#### GIL

| Interface | Mode | Threads | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- | --- | --- |
| ASGI | ST | 1 | 1382883 | 138251 | 1.85ms | 2.627ms |
| ASGI | MT | 1 | 1424993 | 142442 | 1.795ms | 2.539ms |
| ASGI | ST | 2 | 1168817 | 116842 | 2.189ms | 4.229ms |
| ASGI | MT | 2 | 1568523 | 156786 | 1.631ms | 2.317ms |
| ASGI | ST | 4 | 1152149 | 115171 | 2.22ms | 4.828ms |
| ASGI | MT | 4 | 1444546 | 144404 | 1.771ms | 2.372ms |
| RSGI | ST | 1 | 1459687 | 145920 | 1.753ms | 2.33ms |
| RSGI | MT | 1 | 1461514 | 146098 | 1.75ms | 2.372ms |
| RSGI | ST | 2 | 1825870 | 182509 | 1.401ms | 2.211ms |
| RSGI | MT | 2 | 2689030 | 268709 | 0.951ms | 1.432ms |
| RSGI | ST | 4 | 1454667 | 145402 | 1.759ms | 2.974ms |
| RSGI | MT | 4 | 2646244 | 264465 | 0.966ms | 1.442ms |
| WSGI | ST | 1 | 1463178 | 146259 | 1.748ms | 2.377ms |
| WSGI | MT | 1 | 1455053 | 145450 | 1.758ms | 2.502ms |
| WSGI | ST | 2 | 1812082 | 181132 | 1.412ms | 5.804ms |
| WSGI | MT | 2 | 2857591 | 285580 | 0.895ms | 1.731ms |
| WSGI | ST | 4 | 1407681 | 140713 | 1.817ms | 13.522ms |
| WSGI | MT | 4 | 2624389 | 262275 | 0.974ms | 1.822ms |

#### Free-threaded

Tests are run with `--py-runtime tonio` and `--runtime-mode mt`, combining different numbers of runtime threads and Python runtime threads (`--py-runtime-threads`).

| Interface | Threads | Python threads | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- | --- | --- |
| ASGI | 1 | 2 | 1441997 | 144165 | 1.774ms | 2.419ms |
| ASGI | 1 | 4 | 1425340 | 142459 | 1.795ms | 2.443ms |
| ASGI | 2 | 2 | 2530105 | 252839 | 1.011ms | 1.545ms |
| ASGI | 2 | 4 | 2284078 | 228219 | 1.12ms | 1.582ms |
| ASGI | 2 | 6 | 2229751 | 222811 | 1.147ms | 1.6ms |
| ASGI | 4 | 4 | 2227513 | 222550 | 1.148ms | 1.603ms |
| ASGI | 4 | 6 | 2166668 | 216525 | 1.18ms | 1.61ms |
| RSGI | 1 | 2 | 1492143 | 149150 | 1.715ms | 2.288ms |
| RSGI | 1 | 4 | 1464955 | 146460 | 1.746ms | 2.36ms |
| RSGI | 2 | 2 | 2836699 | 283494 | 0.902ms | 1.314ms |
| RSGI | 2 | 4 | 2731934 | 272999 | 0.936ms | 1.436ms |
| RSGI | 2 | 6 | 2614114 | 261283 | 0.978ms | 1.493ms |
| RSGI | 4 | 4 | 3523399 | 352161 | 0.726ms | 1.146ms |
| RSGI | 4 | 6 | 3364957 | 336334 | 0.76ms | 1.149ms |
