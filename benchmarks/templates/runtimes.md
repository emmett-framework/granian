# Granian benchmarks

{{ include './_helpers.tpl' }}

## Python runtimes

Run at: {{ =datetime.datetime.fromtimestamp(data.run_at).strftime('%a %d %b %Y, %H:%M') }}    
Environment: {{ =benv }} (CPUs: {{ =data.cpu }})    
Python version: {{ =data.pyver }}    
Granian version: {{ =data.granian }}

Comparison between the Python runtimes supported by Granian.

Same methodology of the main benchmarks applies, except the AsyncIO runtime is run with `--loop asyncio`.

The *get* benchmark consists of an HTTP GET request returning a 10KB plain-text response (the response is a single static byte string).

The *echo* benchmark consists of an HTTP POST request with a 10KB plain-text body, which will be *streamed* back (the iteration happens in chunks with a dimension depending on the underlying protocol).

The *io* benchmark consists of an HTTP GET request waiting 10ms before returning a 10 bytes plain-text response.

### GIL

#### ASGI

{{ _data = data.results["runtimes_gil"]["asgi"] }}
{{ include './_table.tpl' }}

#### RSGI

{{ _data = data.results["runtimes_gil"]["rsgi"] }}
{{ include './_table.tpl' }}

#### WSGI

{{ _data = data.results["runtimes_gil"]["wsgi"] }}
{{ include './_table.tpl' }}

#### RSGI and WSGI on threads

Comparison between synchronous RSGI and WSGI applications on the threading runtime.

{{ _data = data.results["runtimes_gil"]["sync"] }}
{{ include './_table.tpl' }}

### Free-threaded

The AsyncIO runtime is run with `--workers 2`.    
The tonio runtime is run with `--runtime-threads 4` and `--py-runtime-threads 2`.

#### ASGI

{{ _data = dataft.results["runtimes_ft"]["asgi"] }}
{{ include './_table.tpl' }}

#### RSGI

{{ _data = dataft.results["runtimes_ft"]["rsgi"] }}
{{ include './_table.tpl' }}
