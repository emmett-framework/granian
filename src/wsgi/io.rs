use futures::StreamExt;
use http_body_util::BodyExt;
use hyper::{body, header::HeaderMap};
use pyo3::{prelude::*, pybacked::PyBackedStr};
use std::{
    borrow::Cow,
    sync::{Arc, Mutex},
};
use tokio::sync::{Mutex as AsyncMutex, mpsc, oneshot};

use crate::{
    conversion::headers_from_py,
    http::{HTTPResponseBody, empty_body},
    py::interop::{PyAbortHandle, PyDropGuard},
    runtime::{Runtime, RuntimeRef},
    utils::log_application_callable_exception,
};

// NOTE: for unknown reasons, under some circumstances (`threading` module usage in app?)
//       this gets shared across threads. So it can't be `unsendable` (yet?).
#[pyclass(frozen)]
pub(super) struct WSGIProtocol {
    rt: RuntimeRef,
    tx: Mutex<Option<oneshot::Sender<(u16, HeaderMap, HTTPResponseBody)>>>,
    body: Arc<AsyncMutex<Option<http_body_util::BodyStream<body::Incoming>>>>,
}

impl WSGIProtocol {
    pub fn new(
        rt: RuntimeRef,
        tx: oneshot::Sender<(u16, HeaderMap, HTTPResponseBody)>,
        body: Arc<AsyncMutex<Option<http_body_util::BodyStream<body::Incoming>>>>,
    ) -> Self {
        Self {
            rt,
            tx: Mutex::new(Some(tx)),
            body,
        }
    }

    pub fn tx(&self) -> Option<oneshot::Sender<(u16, HeaderMap, HTTPResponseBody)>> {
        self.tx.lock().unwrap().take()
    }
}

#[pymethods]
impl WSGIProtocol {
    fn response_bytes(&self, status: u16, headers: Vec<(PyBackedStr, PyBackedStr)>, body: Cow<[u8]>) {
        if let Some(tx) = self.tx.lock().unwrap().take() {
            let data: Box<[u8]> = body.into();
            let txbody = http_body_util::Full::new(body::Bytes::from(data))
                .map_err(|e| match e {})
                .boxed();
            let _ = tx.send((status, headers_from_py(headers), txbody));
        }
    }

    fn response_iter(&self, py: Python, status: u16, headers: Vec<(PyBackedStr, PyBackedStr)>, body: Bound<PyAny>) {
        if let Some(tx) = self.tx.lock().unwrap().take() {
            //: chan capacity 2 (the actual number we need for pipelining) * 2 to have some "margin"
            let (body_tx, body_rx) = mpsc::channel::<anyhow::Result<body::Bytes>>(4);

            let body_stream = http_body_util::StreamBody::new(
                tokio_stream::wrappers::ReceiverStream::new(body_rx).map(|item| item.map(body::Frame::data)),
            );
            let txbody = BodyExt::boxed(body_stream);
            let _ = tx.send((status, headers_from_py(headers), txbody));

            let mut closed = false;
            loop {
                if let Some(frame) = match body.call_method0(pyo3::intern!(py, "__next__")) {
                    Ok(chunk_obj) => match chunk_obj.extract::<Cow<[u8]>>() {
                        Ok(chunk) => {
                            let chunk: Box<[u8]> = chunk.into();
                            Some(body::Bytes::from(chunk))
                        }
                        _ => {
                            let _ = body.call_method0(pyo3::intern!(py, "close"));
                            closed = true;
                            None
                        }
                    },
                    Err(err) => {
                        if !err.is_instance_of::<pyo3::exceptions::PyStopIteration>(py) {
                            log_application_callable_exception(py, &err);
                            let _ = py
                                .detach(|| body_tx.blocking_send(Err(anyhow::anyhow!("Closed with outstanding data"))));
                        }
                        let _ = body.call_method0(pyo3::intern!(py, "close"));
                        closed = true;
                        None
                    }
                } {
                    match body_tx.try_send(Ok(frame)) {
                        Ok(()) => continue,
                        Err(mpsc::error::TrySendError::Full(frame)) => {
                            if py.detach(|| body_tx.blocking_send(frame)).is_ok() {
                                continue;
                            }
                        }
                        _ => {}
                    }
                }

                if !closed {
                    let _ = body.call_method0(pyo3::intern!(py, "close"));
                }
                break;
            }
        }
    }

    fn _response_stream(&self, status: u16, headers: Vec<(PyBackedStr, PyBackedStr)>) -> WSGIStreamWriter {
        let (body_tx, body_rx) = mpsc::channel::<anyhow::Result<body::Bytes>>(4);

        if let Some(tx) = self.tx.lock().unwrap().take() {
            let body_stream = http_body_util::StreamBody::new(
                tokio_stream::wrappers::ReceiverStream::new(body_rx).map(|item| item.map(body::Frame::data)),
            );
            let _ = tx.send((status, headers_from_py(headers), BodyExt::boxed(body_stream)));
        }

        WSGIStreamWriter::new(self.rt.clone(), body_tx)
    }

    fn _close(&self) {
        if let Some(tx) = self.tx() {
            let _ = tx.send((500, HeaderMap::new(), empty_body()));
        }

        _ = self.body.blocking_lock().take();
    }
}

#[pyclass(frozen, module = "granian._granian")]
pub(super) struct WSGIStreamWriter {
    rt: RuntimeRef,
    tx: Mutex<Option<mpsc::Sender<anyhow::Result<body::Bytes>>>>,
}

impl WSGIStreamWriter {
    fn new(rt: RuntimeRef, tx: mpsc::Sender<anyhow::Result<body::Bytes>>) -> Self {
        Self {
            rt,
            tx: Mutex::new(Some(tx)),
        }
    }
}

#[pymethods]
impl WSGIStreamWriter {
    fn send(
        &self,
        py: Python,
        chunk: Cow<[u8]>,
        cb_ok: Py<PyAny>,
        cb_err: Py<PyAny>,
    ) -> PyResult<Option<PyAbortHandle>> {
        let chunk: Box<[u8]> = chunk.into();
        let Some(tx) = self.tx.lock().unwrap().clone() else {
            cb_err.call0(py)?;
            return Ok(None);
        };

        match tx.try_send(Ok(body::Bytes::from(chunk))) {
            Ok(()) => cb_ok.call0(py)?,
            Err(mpsc::error::TrySendError::Full(frame)) => {
                let cbg = PyDropGuard::new(self.rt.clone(), (cb_ok, cb_err));
                let task = self.rt.spawn(async move {
                    if tx.send(frame).await.is_ok() {
                        cbg.run(move |py, (cb_ok, cb_err)| {
                            _ = cb_ok.call0(py);
                            drop(cb_err);
                        });
                        return;
                    }
                    cbg.run(move |py, (cb_ok, cb_err)| {
                        _ = cb_err.call0(py);
                        drop(cb_ok);
                    });
                });
                return Ok(Some(PyAbortHandle::new(task.abort_handle())));
            }
            Err(mpsc::error::TrySendError::Closed(_)) => cb_err.call0(py)?,
        };
        Ok(None)
    }

    fn close(&self) {
        _ = self.tx.lock().unwrap().take();
    }

    fn abort(&self) {
        if let Some(tx) = self.tx.lock().unwrap().take() {
            self.rt.spawn(async move {
                _ = tx.send(Err(anyhow::anyhow!("Closed with outstanding data"))).await;
            });
        }
    }
}
