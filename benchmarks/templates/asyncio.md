# Granian benchmarks

{{ include './_helpers.tpl' }}

## AsyncIO-specific benchmarks

Run at: {{ =datetime.datetime.fromtimestamp(data.run_at).strftime('%a %d %b %Y, %H:%M') }}    
Environment: {{ =benv }} (CPUs: {{ =data.cpu }})    
Python version: {{ =data.pyver }}    
Granian version: {{ =data.granian }}

Same methodology of the main benchmarks applies.

### Event loops

Comparison between different AsyncIO event loops on async protocols.

The *io* benchmark consists of an HTTP GET request waiting 10ms before returning a 10 bytes plain-text response.

#### GIL

{{ _data = data.results["loops"] }}
{{ include './_loops_table.tpl' }}

#### Free-threaded

{{ _data = dataft.results["loops"] }}
{{ include './_loops_table.tpl' }}
