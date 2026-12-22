use hyper::{
    body::{Buf, Bytes},
    header,
};
use pyo3::{IntoPyObjectExt, prelude::*, types::PyList};

use crate::{
    http,
    workers::{HTTP1Config, HTTP2Config},
};

pub(crate) struct Utf8BytesToPy(pub tokio_tungstenite::tungstenite::Utf8Bytes);

impl<'p> IntoPyObject<'p> for Utf8BytesToPy {
    type Target = PyAny;
    type Output = Bound<'p, Self::Target>;
    type Error = PyErr;

    fn into_pyobject(self, py: Python<'p>) -> Result<Self::Output, Self::Error> {
        self.0.as_str().into_bound_py_any(py)
    }
}

pub(crate) struct CollectedBytesToPy(pub http_body_util::Collected<Bytes>);

impl<'p> IntoPyObject<'p> for CollectedBytesToPy {
    type Target = PyAny;
    type Output = Bound<'p, Self::Target>;
    type Error = PyErr;

    fn into_pyobject(self, py: Python<'p>) -> Result<Self::Output, Self::Error> {
        let mut buf = self.0.aggregate();
        unsafe {
            let ret = Bound::from_owned_ptr_or_err(
                py,
                pyo3::ffi::PyBytes_FromStringAndSize(std::ptr::null(), buf.remaining().cast_signed()),
            )?;
            let mut dst = pyo3::ffi::PyBytes_AS_STRING(ret.as_ptr()).cast_mut().cast::<u8>();
            while buf.has_remaining() {
                let chunk = buf.chunk();
                let len = chunk.len();
                std::ptr::copy_nonoverlapping(chunk.as_ptr(), dst, len);
                dst = dst.add(len);
                buf.advance(len);
            }
            Ok(ret)
        }
    }
}

pub(crate) fn worker_http1_config_from_py(py: Python, cfg: Option<Py<PyAny>>) -> PyResult<HTTP1Config> {
    let ret = match cfg {
        Some(cfg) => HTTP1Config {
            header_read_timeout: cfg
                .getattr(py, "header_read_timeout")?
                .extract(py)
                .map(core::time::Duration::from_millis)?,
            keep_alive: cfg.getattr(py, "keep_alive")?.extract(py)?,
            max_buffer_size: cfg.getattr(py, "max_buffer_size")?.extract(py)?,
            pipeline_flush: cfg.getattr(py, "pipeline_flush")?.extract(py)?,
        },
        None => HTTP1Config {
            header_read_timeout: core::time::Duration::from_secs(30),
            keep_alive: true,
            max_buffer_size: 8192 + 4096 * 100,
            pipeline_flush: false,
        },
    };
    Ok(ret)
}

pub(crate) fn worker_http2_config_from_py(py: Python, cfg: Option<Py<PyAny>>) -> PyResult<HTTP2Config> {
    let ret = match cfg {
        Some(cfg) => HTTP2Config {
            adaptive_window: cfg.getattr(py, "adaptive_window")?.extract(py)?,
            initial_connection_window_size: cfg.getattr(py, "initial_connection_window_size")?.extract(py)?,
            initial_stream_window_size: cfg.getattr(py, "initial_stream_window_size")?.extract(py)?,
            keep_alive_interval: cfg
                .getattr(py, "keep_alive_interval")?
                .extract(py)
                .ok()
                .map(core::time::Duration::from_millis),
            keep_alive_timeout: core::time::Duration::from_secs(cfg.getattr(py, "keep_alive_timeout")?.extract(py)?),
            max_concurrent_streams: cfg.getattr(py, "max_concurrent_streams")?.extract(py)?,
            max_frame_size: cfg.getattr(py, "max_frame_size")?.extract(py)?,
            max_headers_size: cfg.getattr(py, "max_headers_size")?.extract(py)?,
            max_send_buffer_size: cfg.getattr(py, "max_send_buffer_size")?.extract(py)?,
        },
        None => HTTP2Config {
            adaptive_window: false,
            initial_connection_window_size: 1024 * 1024,
            initial_stream_window_size: 1024 * 1024,
            keep_alive_interval: None,
            keep_alive_timeout: core::time::Duration::from_secs(20),
            max_concurrent_streams: 200,
            max_frame_size: 1024 * 16,
            max_headers_size: 16 * 1024 * 1024,
            max_send_buffer_size: 1024 * 400,
        },
    };
    Ok(ret)
}

pub(crate) struct HeadersFromPy(pub header::HeaderMap);

impl HeadersFromPy {
    pub fn empty() -> Self {
        let mut headers = header::HeaderMap::with_capacity(1);
        headers.insert(header::SERVER, http::HV_SERVER);
        Self(headers)
    }
}

impl<'a, 'py> FromPyObject<'a, 'py> for HeadersFromPy {
    type Error = PyErr;

    fn extract(obj: Borrowed<'a, 'py, PyAny>) -> PyResult<Self> {
        let items = obj.cast::<PyList>()?;
        let mut headers = header::HeaderMap::with_capacity(items.len() + 3);
        for item in items.iter() {
            let (key, value) = item.extract::<(&str, &str)>()?;
            if let (Ok(hkey), Ok(hval)) = (
                header::HeaderName::from_bytes(key.as_bytes()),
                header::HeaderValue::from_str(value),
            ) {
                headers.append(hkey, hval);
            }
        }
        headers.entry(header::SERVER).or_insert(http::HV_SERVER);
        Ok(Self(headers))
    }
}
