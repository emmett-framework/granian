# Granian benchmarks



## AsyncIO-specific benchmarks

Run at: Wed 16 Dec 2026, 16:24    
Environment: AMD Ryzen 7 5700X @ Gentoo Linux 6.18.65 (CPUs: 16)    
Python version: 3.14    
Granian version: 3.0.0

Same methodology of the main benchmarks applies.

### Event loops

Comparison between different AsyncIO event loops on async protocols.

The *io* benchmark consists of an HTTP GET request waiting 10ms before returning a 10 bytes plain-text response.

#### GIL

![ASGI event loops (GIL)](./charts/asyncio_gil_rps.png)

| Request | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| ASGI asyncio get 10KB (c128) | 920031 | 91993 | 1.39ms | 2.472ms |
| ASGI asyncio echo 10KB (iter) (c128) | 315475 | 31548 | 4.055ms | 5.73ms |
| ASGI asyncio io 10ms (c960) | 608105 | 60854 | 15.771ms | 25.261ms |
| ASGI rloop get 10KB (c128) | 1432159 | 143168 | 0.893ms | 1.253ms |
| ASGI rloop echo 10KB (iter) (c128) | 721356 | 72123 | 1.773ms | 2.415ms |
| ASGI rloop io 10ms (c960) | 831231 | 83169 | 11.539ms | 16.259ms |
| ASGI uvloop get 10KB (c128) | 1580741 | 158005 | 0.809ms | 1.173ms |
| ASGI uvloop echo 10KB (iter) (c128) | 784892 | 78476 | 1.63ms | 2.439ms |
| ASGI uvloop io 10ms (c960) | 770516 | 77078 | 12.446ms | 18.586ms |
| ASGI zuvloop get 10KB (c128) | 1567010 | 156645 | 0.816ms | 1.191ms |
| ASGI zuvloop echo 10KB (iter) (c128) | 788117 | 78799 | 1.623ms | 2.309ms |
| ASGI zuvloop io 10ms (c960) | 715603 | 71606 | 13.403ms | 21.328ms |
| RSGI asyncio get 10KB (c128) | 779987 | 77981 | 1.64ms | 2.519ms |
| RSGI asyncio echo 10KB (iter) (c128) | 277319 | 27735 | 4.614ms | 6.415ms |
| RSGI asyncio io 10ms (c960) | 531718 | 53217 | 18.035ms | 24.692ms |
| RSGI rloop get 10KB (c128) | 2287850 | 228617 | 0.559ms | 0.867ms |
| RSGI rloop echo 10KB (iter) (c128) | 756503 | 75638 | 1.691ms | 2.549ms |
| RSGI rloop io 10ms (c960) | 855827 | 85627 | 11.209ms | 14.165ms |
| RSGI uvloop get 10KB (c128) | 2380419 | 237895 | 0.537ms | 0.813ms |
| RSGI uvloop echo 10KB (iter) (c128) | 871541 | 87137 | 1.468ms | 2.362ms |
| RSGI uvloop io 10ms (c960) | 837875 | 83827 | 11.447ms | 15.962ms |
| RSGI zuvloop get 10KB (c128) | 2434791 | 243310 | 0.525ms | 0.766ms |
| RSGI zuvloop echo 10KB (iter) (c128) | 868161 | 86794 | 1.473ms | 2.175ms |
| RSGI zuvloop io 10ms (c960) | 749040 | 74932 | 12.806ms | 19.136ms |


#### Free-threaded

![ASGI event loops (free-threaded)](./charts/asyncio_ft_rps.png)

| Request | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| ASGI asyncio get 10KB (c128) | 1308189 | 130776 | 0.977ms | 1.419ms |
| ASGI asyncio echo 10KB (iter) (c128) | 665563 | 66538 | 1.922ms | 2.602ms |
| ASGI asyncio io 10ms (c960) | 864442 | 86473 | 11.096ms | 11.436ms |
| ASGI rloop get 10KB (c128) | 2315915 | 231433 | 0.552ms | 1.041ms |
| ASGI rloop echo 10KB (iter) (c128) | 1238661 | 123835 | 1.032ms | 1.345ms |
| ASGI rloop io 10ms (c960) | 876163 | 87651 | 10.945ms | 12.006ms |
| ASGI uvloop get 10KB (c128) | 2221532 | 222009 | 0.575ms | 1.09ms |
| ASGI uvloop echo 10KB (iter) (c128) | 1113594 | 111319 | 1.148ms | 1.502ms |
| ASGI uvloop io 10ms (c960) | 826312 | 82666 | 11.607ms | 13.709ms |
| ASGI zuvloop get 10KB (c128) | 2125740 | 212455 | 0.601ms | 1.037ms |
| ASGI zuvloop echo 10KB (iter) (c128) | 1055193 | 105483 | 1.212ms | 1.788ms |
| ASGI zuvloop io 10ms (c960) | 733544 | 73397 | 13.072ms | 15.094ms |
| RSGI asyncio get 10KB (c128) | 1820409 | 181986 | 0.702ms | 1.094ms |
| RSGI asyncio echo 10KB (iter) (c128) | 709299 | 70920 | 1.803ms | 2.303ms |
| RSGI asyncio io 10ms (c960) | 851448 | 85178 | 11.264ms | 11.836ms |
| RSGI rloop get 10KB (c128) | 2329908 | 232839 | 0.548ms | 0.835ms |
| RSGI rloop echo 10KB (iter) (c128) | 1032424 | 103204 | 1.239ms | 2.15ms |
| RSGI rloop io 10ms (c960) | 877782 | 87807 | 10.928ms | 12.134ms |
| RSGI uvloop get 10KB (c128) | 2370087 | 236867 | 0.539ms | 0.866ms |
| RSGI uvloop echo 10KB (iter) (c128) | 1062525 | 106213 | 1.204ms | 2.111ms |
| RSGI uvloop io 10ms (c960) | 826199 | 82654 | 11.61ms | 13.511ms |
| RSGI zuvloop get 10KB (c128) | 2355556 | 235405 | 0.542ms | 0.832ms |
| RSGI zuvloop echo 10KB (iter) (c128) | 1025284 | 102515 | 1.247ms | 1.994ms |
| RSGI zuvloop io 10ms (c960) | 737860 | 73808 | 12.998ms | 15.035ms |

