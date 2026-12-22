use hyper::{
    HeaderMap, Version, body, header,
    http::{request, uri::Authority},
};
use itertools::Itertools;
use percent_encoding::percent_decode_str;
use pyo3::{prelude::*, types::PyDict};
use std::borrow::Cow;
use tokio::sync::oneshot;

use super::{io::WSGIProtocol, types::WSGIBody};
use crate::{
    http::{HTTPProto, HTTPResponseBody},
    net::SockAddr,
    py::interop::ArcApp,
    runtime::{Runtime, RuntimeRef},
};

macro_rules! environ_set {
    ($py:expr, $env:expr, $key:expr, $val:expr) => {
        $env.set_item(pyo3::intern!($py, $key), $val)?
    };
}

#[cfg(not(PyPy))]
const ENVIRON_HEADER_PREFIX: &[u8] = b"HTTP_";
#[cfg(not(PyPy))]
const ENVIRON_HEADER_PREFIX_LEN: usize = ENVIRON_HEADER_PREFIX.len();

#[cfg(not(PyPy))]
macro_rules! environ_header_key {
    ($py:expr, $key:expr) => {{
        let name = $key.as_str().as_bytes();
        unsafe {
            // header names are ASCII-only
            let key = Bound::from_owned_ptr_or_err(
                $py,
                pyo3::ffi::PyUnicode_New((ENVIRON_HEADER_PREFIX_LEN + name.len()).cast_signed(), 127),
            )?;
            let buf = pyo3::ffi::PyUnicode_1BYTE_DATA(key.as_ptr());
            std::ptr::copy_nonoverlapping(ENVIRON_HEADER_PREFIX.as_ptr(), buf, ENVIRON_HEADER_PREFIX_LEN);
            for (idx, &b) in name.iter().enumerate() {
                buf.add(ENVIRON_HEADER_PREFIX_LEN + idx)
                    .write(if b == b'-' { b'_' } else { b.to_ascii_uppercase() });
            }
            key
        }
    }};
}

#[cfg(PyPy)]
macro_rules! environ_header_key {
    ($py:expr, $key:expr) => {{
        let name = $key.as_str().as_bytes();
        let mut key = Vec::with_capacity(5 + name.len());
        key.extend_from_slice(b"HTTP_");
        key.extend(
            name.iter()
                .map(|&b| if b == b'-' { b'_' } else { b.to_ascii_uppercase() }),
        );
        // header names are ASCII-only
        unsafe { String::from_utf8_unchecked(key) }
    }};
}

macro_rules! environ_set_header {
    ($py:expr, $env:expr, $key:expr, $val:expr) => {
        $env.set_item(environ_header_key!($py, $key), $val)?
    };
}

#[inline(always)]
fn pystr_from_latin1<'p>(py: Python<'p>, data: &[u8]) -> PyResult<Bound<'p, PyAny>> {
    unsafe {
        Bound::from_owned_ptr_or_err(
            py,
            pyo3::ffi::PyUnicode_DecodeLatin1(data.as_ptr().cast(), data.len().cast_signed(), std::ptr::null()),
        )
    }
}

#[inline(always)]
fn build_wsgi(
    py: Python,
    server_addr: SockAddr,
    client_addr: SockAddr,
    scheme: HTTPProto,
    mut req: request::Parts,
    protocol: WSGIProtocol,
    body: WSGIBody,
) -> PyResult<(Py<WSGIProtocol>, Bound<PyDict>)> {
    let pq = req.uri.path_and_query();
    let path: Cow<[u8]> = pq.map_or_default(|pq| percent_decode_str(pq.path()).into());
    let query_string = pq.and_then(|pq| pq.query()).unwrap_or_default();
    let proto = Py::new(py, protocol)?;
    let environ = PyDict::new(py);

    environ_set!(
        py,
        environ,
        "SERVER_PROTOCOL",
        match req.version {
            Version::HTTP_10 => "HTTP/1",
            Version::HTTP_11 => "HTTP/1.1",
            Version::HTTP_2 => "HTTP/2",
            Version::HTTP_3 => "HTTP/3",
            _ => "HTTP/1",
        }
    );
    environ_set!(py, environ, "SERVER_NAME", server_addr.ip());
    environ_set!(py, environ, "SERVER_PORT", server_addr.port().to_string());
    environ_set!(py, environ, "REMOTE_ADDR", client_addr.ip());
    environ_set!(py, environ, "REQUEST_METHOD", req.method.as_str());
    environ_set!(py, environ, "PATH_INFO", pystr_from_latin1(py, &path)?);
    environ_set!(
        py,
        environ,
        "QUERY_STRING",
        pystr_from_latin1(py, query_string.as_bytes())?
    );
    environ_set!(py, environ, "wsgi.url_scheme", scheme.as_str());
    environ_set!(py, environ, "wsgi.input", body);

    if let Some(content_type) = req.headers.remove(header::CONTENT_TYPE) {
        environ_set!(py, environ, "CONTENT_TYPE", content_type.to_str().unwrap_or_default());
    }
    if let Some(content_len) = req.headers.remove(header::CONTENT_LENGTH) {
        environ_set!(py, environ, "CONTENT_LENGTH", content_len.to_str().unwrap_or_default());
    }

    for key in req.headers.keys() {
        let mut values = req.headers.get_all(key).iter().map(|v| v.to_str().unwrap_or_default());
        let first = values.next().unwrap();
        match values.next() {
            None => environ_set_header!(py, environ, key, first),
            Some(second) => {
                // cookies can't be joined by commas
                let sep = if key == header::COOKIE { ";" } else { "," };
                environ_set_header!(py, environ, key, [first, second].into_iter().chain(values).join(sep));
            }
        }
    }
    if !req.headers.contains_key(header::HOST) {
        environ_set!(
            py,
            environ,
            "HTTP_HOST",
            req.uri.authority().map_or("", Authority::as_str)
        );
    }

    Ok((proto, environ))
}

#[inline(always)]
pub(crate) fn call_http(
    app: ArcApp,
    rt: RuntimeRef,
    server_addr: SockAddr,
    client_addr: SockAddr,
    scheme: HTTPProto,
    req: request::Parts,
    body: body::Incoming,
) -> oneshot::Receiver<(u16, HeaderMap, HTTPResponseBody)> {
    let (tx, rx) = oneshot::channel();
    let body = WSGIBody::new(rt.clone(), body);
    let protocol = WSGIProtocol::new(rt.clone(), tx, body.inner.clone());

    rt.spawn_blocking(move |py| {
        if let Ok((proto, environ)) = build_wsgi(py, server_addr, client_addr, scheme, req, protocol, body) {
            app.get().handle_request(py, (proto, environ));
        }
    });

    rx
}
