# Granian benchmarks

{{ include './_helpers.tpl' }}

## Concurrency

Run at: {{ =datetime.datetime.fromtimestamp(data.run_at).strftime('%a %d %b %Y, %H:%M') }}    
Environment: {{ =benv }} (CPUs: {{ =data.cpu }})    
Python version: {{ =data.pyver }}    
Granian version: {{ =data.granian }}    

Same methodology of the main benchmarks applies.

The benchmark consists of an HTTP GET request returning a 1KB plain-text response (the response is a single static byte string).

### Workers

#### GIL

{{ _data = data.results["concurrency_p"] }}
{{ include './_workers_table.tpl' }}

#### Free-threaded

{{ _data = dataft.results["concurrency_p"] }}
{{ include './_workers_table.tpl' }}

### Runtime threads

#### GIL

| Interface | Mode | Threads | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- | --- | --- |
{{ for interface in ["asgi", "rsgi", "wsgi"]: }}
{{ for run in data.results["concurrency_t"][interface].values(): }}
{{ ckey = list(run["res"].keys())[0] }}
{{ res = run["res"][ckey] }}
| {{ =interface.upper() }} | {{ =run["m"].upper() }} | {{ =run["t"] }} | {{ =res["requests"]["total"] }} | {{ =res["requests"]["rps"] }} | {{ =fmt_ms(res["latency"]["avg"]) }} | {{ =fmt_ms(res["latency"]["p99"]) }} |
{{ pass }}
{{ pass }}

#### Free-threaded

Tests are run with `--py-runtime tonio` and `--runtime-mode mt`, combining different numbers of runtime threads and Python runtime threads (`--py-runtime-threads`).

| Interface | Threads | Python threads | Total requests | RPS | avg latency | p99 latency |
| --- | --- | --- | --- | --- | --- | --- |
{{ for interface in ["asgi", "rsgi"]: }}
{{ for run in dataft.results["concurrency_tonio"][interface].values(): }}
{{ ckey = list(run["res"].keys())[0] }}
{{ res = run["res"][ckey] }}
| {{ =interface.upper() }} | {{ =run["t"] }} | {{ =run["pt"] }} | {{ =res["requests"]["total"] }} | {{ =res["requests"]["rps"] }} | {{ =fmt_ms(res["latency"]["avg"]) }} | {{ =fmt_ms(res["latency"]["p99"]) }} |
{{ pass }}
{{ pass }}
