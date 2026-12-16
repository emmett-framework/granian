# Granian benchmarks



## AsyncIO-specific benchmarks

Run at: Wed 16 Dec 2026, 01:49    
Environment: AMD Ryzen 7 5700X @ Gentoo Linux 6.18.65 (CPUs: 16)    
Python version: 3.14    
Granian version: 3.0.0

Same methodology of the main benchmarks applies.

### Event loops

Comparison between different AsyncIO event loops on async protocols.

The *io* benchmark consists of an HTTP GET request waiting 10ms before returning a 10 bytes plain-text response.

#### GIL

| Request | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| ASGI asyncio get 10KB (c128) | 942183 | 94207 | 1.357ms | 2.399ms |
| ASGI asyncio echo 10KB (iter) (c128) | 327621 | 32764 | 3.905ms | 5.585ms |
| ASGI asyncio io 10ms (c960) | 620656 | 62112 | 15.452ms | 23.491ms |
| ASGI rloop get 10KB (c128) | 1446088 | 144578 | 0.884ms | 1.24ms |
| ASGI rloop echo 10KB (iter) (c128) | 703531 | 70337 | 1.818ms | 2.591ms |
| ASGI rloop io 10ms (c960) | 830954 | 83131 | 11.542ms | 16.305ms |
| ASGI uvloop get 10KB (c128) | 1529248 | 152875 | 0.836ms | 1.196ms |
| ASGI uvloop echo 10KB (iter) (c128) | 774442 | 77434 | 1.652ms | 2.376ms |
| ASGI uvloop io 10ms (c960) | 785939 | 78626 | 12.204ms | 18.192ms |
| ASGI zuvloop get 10KB (c128) | 1630848 | 163030 | 0.784ms | 1.123ms |
| ASGI zuvloop echo 10KB (iter) (c128) | 814887 | 81481 | 1.57ms | 2.234ms |
| ASGI zuvloop io 10ms (c960) | 721739 | 72220 | 13.288ms | 20.955ms |
| RSGI asyncio get 10KB (c128) | 775777 | 77569 | 1.649ms | 2.469ms |
| RSGI asyncio echo 10KB (iter) (c128) | 194318 | 19440 | 6.584ms | 9.257ms |
| RSGI asyncio io 10ms (c960) | 541836 | 54235 | 17.697ms | 23.753ms |
| RSGI rloop get 10KB (c128) | 2144287 | 214287 | 0.596ms | 0.898ms |
| RSGI rloop echo 10KB (iter) (c128) | 533383 | 53330 | 2.398ms | 3.433ms |
| RSGI rloop io 10ms (c960) | 858032 | 85829 | 11.179ms | 14.094ms |
| RSGI uvloop get 10KB (c128) | 2402209 | 240060 | 0.532ms | 0.797ms |
| RSGI uvloop echo 10KB (iter) (c128) | 637226 | 63710 | 2.007ms | 2.885ms |
| RSGI uvloop io 10ms (c960) | 842977 | 84319 | 11.373ms | 15.552ms |
| RSGI zuvloop get 10KB (c128) | 2433747 | 243221 | 0.525ms | 0.753ms |
| RSGI zuvloop echo 10KB (iter) (c128) | 674805 | 67466 | 1.896ms | 2.596ms |
| RSGI zuvloop io 10ms (c960) | 740241 | 74068 | 12.956ms | 19.924ms |


#### Free-threaded

| Request | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- |
| ASGI asyncio get 10KB (c128) | 1312813 | 131246 | 0.974ms | 1.397ms |
| ASGI asyncio echo 10KB (iter) (c128) | 672471 | 67239 | 1.902ms | 2.497ms |
| ASGI asyncio io 10ms (c960) | 862506 | 86277 | 11.12ms | 13.021ms |
| ASGI rloop get 10KB (c128) | 2225929 | 222469 | 0.574ms | 1.118ms |
| ASGI rloop echo 10KB (iter) (c128) | 1205919 | 120551 | 1.06ms | 1.882ms |
| ASGI rloop io 10ms (c960) | 870098 | 87050 | 11.02ms | 12.196ms |
| ASGI uvloop get 10KB (c128) | 2264946 | 226342 | 0.564ms | 1.048ms |
| ASGI uvloop echo 10KB (iter) (c128) | 1125602 | 112515 | 1.136ms | 1.71ms |
| ASGI uvloop io 10ms (c960) | 834415 | 83487 | 11.491ms | 13.413ms |
| ASGI zuvloop get 10KB (c128) | 2109893 | 210819 | 0.606ms | 0.996ms |
| ASGI zuvloop echo 10KB (iter) (c128) | 1060191 | 105983 | 1.206ms | 1.777ms |
| ASGI zuvloop io 10ms (c960) | 731114 | 73149 | 13.119ms | 15.264ms |
| RSGI asyncio get 10KB (c128) | 1818475 | 181796 | 0.703ms | 0.947ms |
| RSGI asyncio echo 10KB (iter) (c128) | 507873 | 50786 | 2.519ms | 2.751ms |
| RSGI asyncio io 10ms (c960) | 850961 | 85132 | 11.271ms | 11.763ms |
| RSGI rloop get 10KB (c128) | 2333951 | 233271 | 0.547ms | 0.827ms |
| RSGI rloop echo 10KB (iter) (c128) | 950912 | 95072 | 1.345ms | 2.062ms |
| RSGI rloop io 10ms (c960) | 870383 | 87072 | 11.02ms | 12.262ms |
| RSGI uvloop get 10KB (c128) | 2369748 | 236792 | 0.539ms | 0.859ms |
| RSGI uvloop echo 10KB (iter) (c128) | 875371 | 87518 | 1.461ms | 2.346ms |
| RSGI uvloop io 10ms (c960) | 822855 | 82324 | 11.656ms | 13.707ms |
| RSGI zuvloop get 10KB (c128) | 2344972 | 234333 | 0.545ms | 0.844ms |
| RSGI zuvloop echo 10KB (iter) (c128) | 806347 | 80617 | 1.586ms | 2.599ms |
| RSGI zuvloop io 10ms (c960) | 736241 | 73675 | 13.024ms | 14.985ms |

