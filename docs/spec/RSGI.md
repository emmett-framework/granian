# RSGI Specification

**Version:** 2.0

## Abstract

This document proposes a standard interface between Rust network protocol servers (particularly web servers) and Python applications, intended to allow the handling of multiple common protocol styles (including HTTP, HTTP/2, and WebSocket).

This base specification is intended to fix in place the set of APIs by which these servers interact and run application code; each supported protocol (such as HTTP) has a sub-specification that outlines how to handle it in a specific way.

## Rationale

The ASGI specification works well in a *Python-only world*, allowing the same great flexibility WSGI introduced. However, its design is irrevocably tied to the Python language itself, and the AsyncIO implementation. For instance, ASGI design is built around the idea that the socket transport and the threading paradigm is handled by Python itself; a condition that might lead to inefficient paradigms when looking at implementation coming from different languages. We can summarise this concept into this phrase: *ASGI expects the lower protocol to be handled by Python*.

As the abstract suggests, RSGI is designed to solve the inefficiencies we described for servers written in the Rust language, where the actual I/O communication and threading components are handled outside the Python interpreter, to allow applications to take advantage of the performance provided by the protocol implementation.

RSGI attempts to preserve a simple application interface like ASGI does, while providing an abstraction that allows data to be sent and received through Rust built protocols. This is why, for example, RSGI keeps the same interfaces on the application layer both for HTTP requests and Websockets, but expects different usage of those interfaces based on the protocols: unlike ASGI, requests won't be handled using *messages*.

As we said, RSGI is not built around the idea of Python handling the lower protocols, and thus its design is not meant to preserve interoperability with ASGI and WSGI: the I/O fundamentals changed, and supporting the previous one would have been a flawed decision since its begin.

RSGI is also not built around a specific Python runtime: the protocol is defined in terms of callbacks, and it's up to servers to expose it to applications in a form that fits the runtime those applications run on.

Its primary goal is to provide a way to write HTTP/1, HTTP/2, HTTP/3 and WebSocket code in Python, taking advantage of an efficient lower protocol.

## Overview

RSGI consists of two different components:

- A protocol server, which terminates sockets and translates them into connections and per-connection objects.
- An application, which lives inside a protocol server, is called once per connection, and handles connections events as they happen, emitting its own events back when necessary.

Like ASGI, the server hosts the application inside it, and dispatches incoming requests to it in a standardized format. Unlike ASGI, applications are not bound to a specific Python runtime: the server communicates through a protocol defined in terms of callbacks, and exposes it to applications through a *binding*, where the operations that need to wait do so in the way of the runtime the application runs on.

There are two separate parts to an RSGI connection:

- A *connection scope*, like ASGI, which represents a protocol connection to a user and survives until the connection closes.
- A *connection protocol* interface the application can interact with, that will responsible of trasmitting data from and to the client.

Applications are consequently called with a connection scope and a connection protocol to interact with.

Each call of the application callable maps to a single incoming “socket” or connection, and is expected to last the lifetime of that connection plus a little longer if there is cleanup to do.

## Applications

RSGI applications should be a single callable:

```
function application(scope, protocol)
```

- `scope`: the connection scope information, an object that contains type key specifying the protocol that is incoming and the relevant information
- `protocol`: an object with methods to communicate data

The application is called in the way of the runtime it runs on: for instance, on runtimes based on `async`/`await` the application is a coroutine function.

The application is called once per "connection". The definition of a connection and its lifespan are dictated by the protocol specification in question. For example, with HTTP it is one request, whereas for a WebSocket it is a single WebSocket connection.

The protocol-specific sub-specifications cover scope and protocol specifications.

### Applications' additional methods

RSGI specification also includes the following additional methods for applications.

#### `__rsgi__` method

RSGI applications intended to support additional protocols which bind to an async callable like ASGI can expose the more specific `__rsgi__` method interface in place of the default call.    
For instance, an application supporting both RSGI and ASGI protocols will look like the following:

```python
class App:
    async def __call__(self, scope, receive, send):
        # ASGI protocol handling
    
    async def __rsgi__(self, scope, protocol):
        # RSGI protocol handling
```

RSGI compliant servers should prefer the `__rsgi__` method over `__call__` when present.

#### `__rsgi_init__` method

The init method provides a way for RSGI applications to perform initialization operations during server startup.

The signature of `__rsgi_init__` is defined as follows:

```
function __rsgi_init__()
```

Thus, an application exposing the RSGI init interface might look like the following:

```python
class App:
    def __rsgi_init__(self):
        some_init_task()

    async def __rsgi__(self, scope, protocol):
        # RSGI protocol handling
```

#### `__rsgi_del__` method

The del method provides a way for RSGI applications to perform cleanup operations during server shutdown.

The signature of `__rsgi_del__` is defined as follows:

```
function __rsgi_del__()
```

Thus, an application exposing the RSGI del interface might look like the following:

```python
class App:
    def __rsgi_del__(self):
        some_cleanup_task()

    async def __rsgi__(self, scope, protocol):
        # RSGI protocol handling
```

## Protocols

Every protocol sub-specification defines a connection scope and a *protocol interface*: an object where the operations that need to wait accept callbacks.

Methods accepting callbacks don't wait for the operation to complete: they return a *handle*, a callable accepting no arguments that cancels the pending operation. When a method accepts both a success callback and an error callback, the server calls either the first or the latter, never both, and only once. Error callbacks are called with no arguments.

Applications don't interact with the protocol interface directly, but with the *binding interface* the server exposes for the runtime the application runs on. A binding interface provides the same methods of the protocol interface, with the difference that the ones accepting callbacks wait for the operation to complete, in the way of the runtime: they accept no callbacks, and they return what the success callback would have received. For instance, a `read(on_data, on_error) -> handle` method in the protocol interface becomes `read() -> data` in the binding interface.

When a method is called in violation of the protocol, it raises an exception. In binding interfaces, a method also raises an exception when the protocol interface would have called the error callback. The exception classes are defined by the server, and inherit from `RuntimeError`.

### HTTP protocol

The HTTP format covers HTTP/1.0, HTTP/1.1 and HTTP/2. The HTTP version is available as a string in the scope.

#### HTTP connection scope

HTTP connections have a single-request connection scope - that is, your application will be called at the start of the request, and will last until the end of that specific request, even if the underlying socket is still open and serving multiple requests.

If you hold a response open for long-polling or similar, the connection scope will persist until the response closes from either the client or server side.

The scope object for HTTP protocol is defined as follows:

```python
class Scope:
    proto: Literal['http'] = 'http'
    rsgi_version: str
    http_version: str
    server: str
    client: str
    scheme: str
    method: str
    path: str
    query_string: str
    headers: Mapping[str, str]
    authority: Optional[str]
```

And here are descriptions for the upper attributes:

- `rsgi_version`: a string containing the version of the RSGI spec
- `http_version`: a string containing the HTTP version (one of "1", "1.1" or "2")
- `server`: a string in the format `{address}:{port}`, where host is the listening address for this server, and port is the integer listening port
- `client`: a string in the format `{address}:{port}`, where host is the remote host's address and port is the remote port
- `scheme`: URL scheme portion (one of "http" or "https")
- `method`: the HTTP method name, uppercased
- `path`: HTTP request target excluding any query string
- `query_string`: URL portion after the `?`
- `headers`: a mapping-like object, where key is the header name, and value is the header value; header names are always lower-case; a `get_all` method returns a list of all the header values for the given key
- `authority`: an optional string containing the relevant pseudo-header (empty on HTTP versions prior to 2)

#### HTTP protocol interface

HTTP protocol object implements two methods to receive the request body, six different methods to send data, one method to watch for client disconnection, and one method to close the protocol, in particular:

- `read` to receive the entire body in `bytes` format
- `reader` to receive the body in `bytes` chunks
- `watch` to watch for client disconnection
- `write` to send back an empty response
- `write_str` to send back a response with a `str` body
- `write_bytes` to send back a response with `bytes` body
- `write_file` to send back a file response (from its path)
- `write_file_range` to send back a file range response (from its path)
- `writer` to start a stream response
- `close` to tell the server the application is done with the request

All the upper-mentioned response methods accepts an integer `status` parameter, a list of string tuples for the `headers` parameter, and the relevant typed `body` parameter (if applicable):

```
function read(on_data, on_error) -> handle
function reader() -> reader
function watch(on_disconnect) -> handle
function write(status, headers)
function write_str(status, headers, body)
function write_bytes(status, headers, body)
function write_file(status, headers, file)
function write_file_range(status, headers, file, start, end)
function writer(status, headers) -> writer
function close()
```

The `read` method calls `on_data` with the entire body, or `on_error` if reading the body failed. In case the body was already consumed there's nothing to wait for: `read` returns `None` in place of the handle, and no callback gets called.

The `reader` method will return a *reader object*, which implements a single method:

```
function read(on_data, on_error) -> handle
```

The `on_data` callback is called with two arguments: a `bytes` chunk of the body, and a boolean flag telling whether the body is over. When the flag is set, the chunk is the last one, and it might be empty. The `on_error` callback is called if reading the body failed. Once the body is over, or reading it failed, the reader can't be used anymore: any following `read` will call `on_error`. In binding interfaces, the reader object can also be iterated to receive the chunks.

Calling `reader` when the body was already consumed is a protocol violation.

The `watch` method calls `on_disconnect`, with no arguments, once the client has disconnected. In case the disconnection was already notified there's nothing to wait for: `watch` returns `None` in place of the handle, and the callback doesn't get called.

> **Note:** as HTTP supports keep-alived connections, the lifecycle of the client connection might not be the same of the single request. This is why the RSGI specification doesn't imply `watch` should notify in case a client sends multiple requests within the same connection, and thus the protocol delegates to the application the responsibility to cancel the disconnection watcher once the response is sent.

Only one response can be sent: once a response method was called, any following call to `write`, `write_str`, `write_bytes`, `write_file` and `write_file_range` is ignored, while calling `writer` is a protocol violation.

The `write_file_range` method accepts the additional `start` and `end` parameters, which represent the initial and final positions of the range to read from the file. The range is inclusive of the start and exclusive of the end (as the stdlib `range` function).

> **Note:** for both `write_file` and `write_file_range` methods, the RSGI protocol delegates the responsibility of producing correct headers to the application.

The `writer` method will return a *writer object*, which implements three methods:

```
function write_bytes(bytes, on_done, on_error) -> handle
function write_str(str, on_done, on_error) -> handle
function abort() -> bool
```

The `on_done` callback is called, with no arguments, once the content was accepted for delivery. The `on_error` callback is called if the response stream is closed or was aborted.

The `abort` method interrupts the response stream, in a way the client can tell the response is incomplete. It returns a boolean telling whether the call interrupted the stream. Once the stream was aborted, any following write calls `on_error`.

The `close` method tells the server the application is done with the request. If no response was sent at that point, the server sends back an empty response with a `500` status. This method is not part of the binding interface: is responsibility of the binding to call it once the application is done.

### Websocket protocol

WebSockets share some HTTP details - they have a path and headers - but also have more state. Again, most of that state is in the scope, which will live as long as the socket does.

#### Websocket connection scope

WebSocket connections' scope lives as long as the socket itself - if the application dies the socket should be closed, and vice-versa.

The scope object for Websocket protocol is defined as follows:

```python
class Scope:
    proto: Literal['ws'] = 'ws'
    rsgi_version: str
    http_version: str
    server: str
    client: str
    scheme: str
    method: str
    path: str
    query_string: str
    headers: Mapping[str, str]
    authority: Optional[str]
```

And here are descriptions for the upper attributes:

- `rsgi_version`: a string containing the version of the RSGI spec
- `http_version`: a string containing the HTTP version (one of "1", "1.1" or "2")
- `server`: a string in the format `{address}:{port}`, where host is the listening address for this server, and port is the integer listening port
- `client`: a string in the format `{address}:{port}`, where host is the remote host's address and port is the remote port
- `scheme`: URL scheme portion (one of "http" or "https")
- `method`: the HTTP method name, uppercased
- `path`: HTTP request target excluding any query string
- `query_string`: URL portion after the `?`
- `headers`: a mapping-like object, where key is the header name, and value is the header value; header names are always lower-case; a `get_all` method returns a list of all the header values for the given key
- `authority`: an optional string containing the relevant pseudo-header (empty on HTTP versions prior to 2)

#### Websocket protocol interface

Websocket protocol object implements two interface methods:

- the `accept` method
- the `close` method

```
function accept(on_accept, on_error) -> handle
function close(status)
```

The `accept` method calls `on_accept` with two arguments, a *reader object* and a *writer object*, or `on_error` if the connection couldn't be accepted. Calling `accept` more than once is a protocol violation.

The reader object implements a single method, which calls `on_message` with a single incoming message, or `on_error` if the message couldn't be received:

```
function read(on_message, on_error) -> handle
```

The writer object implements two methods to produce outgoing messages, from `bytes` and `str` contents respectively. The `on_done` callback is called, with no arguments, once the message was sent, and `on_error` if the message couldn't be sent:

```
function write_bytes(bytes, on_done, on_error) -> handle
function write_str(str, on_done, on_error) -> handle
function close(code)
```

The `close` method closes the writer, with `code` being the one sent to the client in the close frame. Once closed, the writer can't be used anymore: any following write will call `on_error`.

In RSGI websockets' incoming messages consist of objects with the form:

```python
class WebsocketMessage:
    kind: int
    data: Optional[Union[bytes, str]]
```

where `kind` is an integer with the following values:

| value | description |
| --- | --- |
| 0 | Websocket closed by client |
| 1 | Bytes message |
| 2 | String message |
