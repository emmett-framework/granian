use futures::StreamExt;
use http_body_util::BodyExt;
use hyper::body::{self, Bytes};
use pyo3::{
    IntoPyObjectExt,
    prelude::*,
    types::{PyBytes, PyList},
};
use std::sync::{Arc, Mutex};
use tokio::sync::Mutex as AsyncMutex;
use tokio_util::bytes::{BufMut, BytesMut};

use crate::{
    conversion::CollectedBytesToPy,
    py::interop::{PyAbortHandle, PyDropGuard},
    runtime::{Runtime, RuntimeRef},
};

const LINE_SPLIT: u8 = u8::from_be_bytes(*b"\n");

#[pyclass(frozen, module = "granian._granian")]
pub(crate) struct WSGIBody {
    rt: RuntimeRef,
    pub(super) inner: Arc<AsyncMutex<Option<http_body_util::BodyStream<body::Incoming>>>>,
    buffer: Arc<Mutex<BytesMut>>,
}

impl WSGIBody {
    pub fn new(rt: RuntimeRef, body: body::Incoming) -> Self {
        Self {
            rt,
            inner: Arc::new(AsyncMutex::new(Some(http_body_util::BodyStream::new(body)))),
            buffer: Arc::new(Mutex::new(BytesMut::new())),
        }
    }

    async fn fill_buffer_line(
        stream: Arc<AsyncMutex<Option<http_body_util::BodyStream<body::Incoming>>>>,
        buffer: Arc<Mutex<BytesMut>>,
    ) -> Option<usize> {
        let mut guard = stream.lock().await;
        let stream = guard.as_mut()?;
        while let Some(chunk) = stream.next().await {
            let data = chunk.map_or(body::Bytes::new(), |buf| buf.into_data().unwrap_or_default());
            let split = memchr::memchr(LINE_SPLIT, &data);
            let mut buffer = buffer.lock().unwrap();
            let offset = buffer.len();
            buffer.put(data);
            if let Some(pos) = split {
                return Some(offset + pos + 1);
            }
        }
        None
    }

    async fn fill_buffer_size(
        stream: Arc<AsyncMutex<Option<http_body_util::BodyStream<body::Incoming>>>>,
        buffer: Arc<Mutex<BytesMut>>,
        size: usize,
    ) {
        let mut guard = stream.lock().await;
        if let Some(stream) = guard.as_mut() {
            if buffer.lock().unwrap().len() >= size {
                return;
            }

            while let Some(chunk) = stream.next().await {
                let mut buffer = buffer.lock().unwrap();
                buffer.put(chunk.map_or(body::Bytes::new(), |buf| buf.into_data().unwrap_or_default()));
                if buffer.len() >= size {
                    break;
                }
            }
        }
    }

    fn _readline(&self, py: Python) -> Bytes {
        {
            let mut buffer = self.buffer.lock().unwrap();
            if let Some(next_split) = memchr::memchr(LINE_SPLIT, &buffer) {
                return buffer.split_to(next_split + 1).freeze();
            }
        }

        let inner = self.inner.clone();
        let line_end = py.detach(|| {
            self.rt
                .inner
                .block_on(WSGIBody::fill_buffer_line(inner, self.buffer.clone()))
        });

        let mut buffer = self.buffer.lock().unwrap();
        let line_end = line_end.unwrap_or(buffer.len());
        buffer.split_to(line_end).freeze()
    }
}

#[pymethods]
impl WSGIBody {
    fn __iter__(pyself: PyRef<'_, Self>) -> PyRef<'_, Self> {
        pyself
    }

    fn __next__(&self, py: Python) -> Option<Bytes> {
        let line = self._readline(py);
        match line.len() {
            0 => None,
            _ => Some(line),
        }
    }

    #[pyo3(signature = (size=None))]
    fn read<'p>(&self, py: Python<'p>, size: Option<usize>) -> PyResult<Bound<'p, PyAny>> {
        match size {
            None => {
                let inner = self.inner.clone();
                let data = py.detach(|| {
                    self.rt.inner.block_on(async move {
                        let mut inner = inner.lock().await;
                        match inner.take() {
                            Some(stream) => BodyExt::collect(stream).await.unwrap_or_default(),
                            None => http_body_util::Collected::default(),
                        }
                    })
                });
                CollectedBytesToPy(data).into_bound_py_any(py)
            }
            Some(size) => {
                let data = match size {
                    0 => Bytes::new(),
                    size => {
                        let inner = self.inner.clone();
                        py.detach(|| {
                            self.rt.inner.block_on(async move {
                                WSGIBody::fill_buffer_size(inner, self.buffer.clone(), size).await;
                            });
                        });

                        let mut buffer = self.buffer.lock().unwrap();
                        let limit = buffer.len();
                        let rsize = if size > limit { limit } else { size };
                        buffer.split_to(rsize).freeze()
                    }
                };
                data.into_bound_py_any(py)
            }
        }
    }

    #[pyo3(signature = (_size=None))]
    fn readline(&self, py: Python, _size: Option<usize>) -> Bytes {
        self._readline(py)
    }

    #[pyo3(signature = (_hint=None))]
    fn readlines<'p>(&self, py: Python<'p>, _hint: Option<Py<PyAny>>) -> PyResult<Bound<'p, PyList>> {
        let inner = self.inner.clone();
        let data = py.detach(|| {
            self.rt.inner.block_on(async move {
                let mut inner = inner.lock().await;
                match inner.take() {
                    Some(stream) => BodyExt::collect(stream)
                        .await
                        .map_or(Bytes::new(), http_body_util::Collected::to_bytes),
                    None => Bytes::new(),
                }
            })
        });
        let lines: Vec<Bound<PyBytes>> = data
            .split_inclusive(|&c| c == LINE_SPLIT)
            .map(|item| PyBytes::new(py, item))
            .collect();
        PyList::new(py, lines)
    }

    #[pyo3(signature = (size, cb))]
    fn _read_cb(&self, py: Python, size: Option<usize>, cb: Py<PyAny>) -> PyResult<Option<PyAbortHandle>> {
        match size {
            None => {
                let inner = self.inner.clone();
                let cbg = PyDropGuard::new(self.rt.clone(), cb);
                let task = self.rt.spawn(async move {
                    let mut inner = inner.lock().await;
                    let data = match inner.take() {
                        Some(stream) => BodyExt::collect(stream).await.unwrap_or_default(),
                        None => http_body_util::Collected::default(),
                    };
                    cbg.run(move |py, cb| {
                        _ = cb.call1(py, (CollectedBytesToPy(data),));
                    });
                });
                Ok(Some(PyAbortHandle::new(task.abort_handle())))
            }
            Some(0) => {
                cb.call1(py, (Bytes::new(),))?;
                Ok(None)
            }
            Some(size) => {
                {
                    let mut buffer = self.buffer.lock().unwrap();
                    if buffer.len() >= size {
                        let data = buffer.split_to(size).freeze();
                        drop(buffer);
                        cb.call1(py, (data,))?;
                        return Ok(None);
                    }
                }

                let inner = self.inner.clone();
                let buffer = self.buffer.clone();
                let cbg = PyDropGuard::new(self.rt.clone(), cb);
                let task = self.rt.spawn(async move {
                    WSGIBody::fill_buffer_size(inner, buffer.clone(), size).await;
                    let data = {
                        let mut buffer = buffer.lock().unwrap();
                        let limit = buffer.len();
                        let rsize = if size > limit { limit } else { size };
                        buffer.split_to(rsize).freeze()
                    };
                    cbg.run(move |py, cb| {
                        _ = cb.call1(py, (data,));
                    });
                });
                Ok(Some(PyAbortHandle::new(task.abort_handle())))
            }
        }
    }

    fn _readline_cb(&self, py: Python, cb: Py<PyAny>) -> PyResult<Option<PyAbortHandle>> {
        {
            let mut buffer = self.buffer.lock().unwrap();
            if let Some(next_split) = memchr::memchr(LINE_SPLIT, &buffer) {
                let line = buffer.split_to(next_split + 1).freeze();
                drop(buffer);
                cb.call1(py, (line,))?;
                return Ok(None);
            }
        }

        let inner = self.inner.clone();
        let buffer = self.buffer.clone();
        let cbg = PyDropGuard::new(self.rt.clone(), cb);
        let task = self.rt.spawn(async move {
            let line_end = WSGIBody::fill_buffer_line(inner, buffer.clone()).await;
            let line = {
                let mut buffer = buffer.lock().unwrap();
                let line_end = line_end.unwrap_or(buffer.len());
                buffer.split_to(line_end).freeze()
            };
            cbg.run(move |py, cb| {
                _ = cb.call1(py, (line,));
            });
        });
        Ok(Some(PyAbortHandle::new(task.abort_handle())))
    }
}
