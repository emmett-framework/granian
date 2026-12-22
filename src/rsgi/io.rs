use futures::{StreamExt, sink::SinkExt};
use http_body_util::BodyExt;
use hyper::body;
use pyo3::prelude::*;
use std::{
    borrow::Cow,
    sync::{Arc, Mutex, RwLock, atomic},
};
use tokio::sync::{Mutex as AsyncMutex, Notify, SetOnce, mpsc, oneshot};
use tokio_tungstenite::tungstenite::Message;

use super::{
    conversion, errors,
    types::{PyResponse, PyResponseBody, PyResponseFile, PyResponseFileRange},
};
use crate::{
    conversion::{CollectedBytesToPy, HeadersFromPy},
    py::interop::{PyAbortHandle, PyDropGuard},
    runtime::{Runtime, RuntimeRef},
    utils::ResponseBodyStream,
    ws::{HyperWebsocket, UpgradeData, WSRxStream, WSTxStream},
};

pub(crate) type WebsocketDetachedTransport = (i32, u16, bool, Option<WSTxStream>);

#[pyclass(frozen, module = "granian._granian", name = "RSGIHTTPProtocol")]
pub(super) struct HTTPProtocol {
    rt: RuntimeRef,
    disconnect_guard: Arc<SetOnce<()>>,
    tx: Mutex<Option<oneshot::Sender<PyResponse>>>,
    body: Mutex<Option<body::Incoming>>,
    // NOTE: PyPy's GC frees the reader late, thus we need to drop the stream in `tx()`
    #[cfg(PyPy)]
    body_stream: Arc<AsyncMutex<Option<http_body_util::BodyStream<body::Incoming>>>>,
    disconnected: Arc<atomic::AtomicBool>,
}

impl HTTPProtocol {
    pub fn new(
        rt: RuntimeRef,
        disconnect_guard: Arc<SetOnce<()>>,
        tx: oneshot::Sender<PyResponse>,
        body: body::Incoming,
    ) -> Self {
        Self {
            rt,
            disconnect_guard,
            tx: Mutex::new(Some(tx)),
            body: Mutex::new(Some(body)),
            #[cfg(PyPy)]
            body_stream: Arc::new(AsyncMutex::new(None)),
            disconnected: Arc::new(atomic::AtomicBool::new(false)),
        }
    }

    pub fn tx(&self) -> Option<oneshot::Sender<PyResponse>> {
        _ = self.body.lock().unwrap().take();
        #[cfg(PyPy)]
        {
            _ = self.body_stream.try_lock().map(|mut guard| guard.take());
        }
        self.tx.lock().unwrap().take()
    }
}

#[pymethods]
impl HTTPProtocol {
    fn read(&self, cb_ok: Py<PyAny>, cb_err: Py<PyAny>) -> Option<PyAbortHandle> {
        if let Some(rx) = self.body.lock().unwrap().take() {
            let cbg = PyDropGuard::new(self.rt.clone(), (cb_ok, cb_err));
            let task = self.rt.spawn(async move {
                match rx.collect().await {
                    Ok(data) => cbg.run(move |py, (cb_ok, cb_err)| {
                        _ = cb_ok.call1(py, (CollectedBytesToPy(data),));
                        drop(cb_err);
                    }),
                    _ => cbg.run(move |py, (cb_ok, cb_err)| {
                        _ = cb_err.call0(py);
                        drop(cb_ok);
                    }),
                }
            });
            return Some(PyAbortHandle::new(task.abort_handle()));
        }
        None
    }

    #[cfg(not(PyPy))]
    fn reader(&self) -> PyResult<HTTPReader> {
        if let Some(rx) = self.body.lock().unwrap().take() {
            let stream = Arc::new(AsyncMutex::new(Some(http_body_util::BodyStream::new(rx))));
            return Ok(HTTPReader::new(self.rt.clone(), stream));
        }
        errors::error_proto!()
    }

    #[cfg(PyPy)]
    fn reader(&self) -> PyResult<HTTPReader> {
        if let Some(rx) = self.body.lock().unwrap().take() {
            let mut stream = self.body_stream.blocking_lock();
            *stream = Some(http_body_util::BodyStream::new(rx));
            return Ok(HTTPReader::new(self.rt.clone(), self.body_stream.clone()));
        }
        errors::error_proto!()
    }

    #[pyo3(signature = (status=200, headers=HeadersFromPy::empty()))]
    fn write(&self, status: u16, headers: HeadersFromPy) {
        if let Some(tx) = self.tx.lock().unwrap().take() {
            _ = tx.send(PyResponse::Body(PyResponseBody::empty(status, headers.0)));
        }
    }

    #[pyo3(signature = (status=200, headers=HeadersFromPy::empty(), body=vec![].into()))]
    fn write_bytes(&self, status: u16, headers: HeadersFromPy, body: Cow<[u8]>) {
        if let Some(tx) = self.tx.lock().unwrap().take() {
            _ = tx.send(PyResponse::Body(PyResponseBody::from_bytes(
                status,
                headers.0,
                body.into(),
            )));
        }
    }

    #[pyo3(signature = (status=200, headers=HeadersFromPy::empty(), body=String::new()))]
    fn write_str(&self, status: u16, headers: HeadersFromPy, body: String) {
        if let Some(tx) = self.tx.lock().unwrap().take() {
            _ = tx.send(PyResponse::Body(PyResponseBody::from_string(status, headers.0, body)));
        }
    }

    #[pyo3(signature = (status, headers, file))]
    fn write_file(&self, status: u16, headers: HeadersFromPy, file: String) {
        if let Some(tx) = self.tx.lock().unwrap().take() {
            _ = tx.send(PyResponse::File(PyResponseFile::new(status, headers.0, file)));
        }
    }

    #[pyo3(signature = (status, headers, file, start, end))]
    fn write_file_range(
        &self,
        status: u16,
        headers: HeadersFromPy,
        file: String,
        start: u64,
        end: u64,
    ) -> PyResult<()> {
        if start >= end {
            return Err(pyo3::exceptions::PyValueError::new_err("Invalid range"));
        }
        if let Some(tx) = self.tx.lock().unwrap().take() {
            _ = tx.send(PyResponse::FileRange(PyResponseFileRange::new(
                status, headers.0, file, start, end,
            )));
        }
        Ok(())
    }

    #[pyo3(signature = (status=200, headers=HeadersFromPy::empty()))]
    fn writer(&self, status: u16, headers: HeadersFromPy) -> PyResult<HTTPWriter> {
        if let Some(tx) = self.tx.lock().unwrap().take() {
            let (body_tx, body_stream) = ResponseBodyStream::new(self.disconnect_guard.clone());
            _ = tx.send(PyResponse::Body(PyResponseBody::new(
                status,
                headers.0,
                BodyExt::boxed(body_stream),
            )));
            return Ok(HTTPWriter::new(self.rt.clone(), body_tx));
        }
        errors::error_proto!()
    }

    fn watch(&self, cb: Py<PyAny>) -> Option<PyAbortHandle> {
        if self.disconnected.load(atomic::Ordering::Acquire) {
            return None;
        }

        let guard = self.disconnect_guard.clone();
        let state = self.disconnected.clone();
        let cbg = PyDropGuard::new(self.rt.clone(), cb);
        let task = self.rt.spawn(async move {
            guard.wait().await;
            state.store(true, atomic::Ordering::Release);
            cbg.run(move |py, cb| {
                _ = cb.call0(py);
            });
        });
        Some(PyAbortHandle::new(task.abort_handle()))
    }

    fn close(&self) {
        if let Some(tx) = self.tx() {
            let _ = tx.send(PyResponse::Body(PyResponseBody::empty(500, HeadersFromPy::empty().0)));
        }
    }

    fn _read_asyncio<'p>(&self, py: Python<'p>) -> PyResult<Bound<'p, PyAny>> {
        if let Some(rx) = self.body.lock().unwrap().take() {
            return crate::py::asyncio::future_into_asyncio_futlike(self.rt.clone(), py, async move {
                match rx.collect().await {
                    Ok(data) => crate::py::asyncio::FutureResultToPy::Bytes(CollectedBytesToPy(data)),
                    _ => crate::py::asyncio::FutureResultToPy::Err(errors::error_read!()),
                }
            });
        }
        errors::error_proto!()
    }

    fn _watch_asyncio<'p>(&self, py: Python<'p>) -> PyResult<Bound<'p, PyAny>> {
        if self.disconnected.load(atomic::Ordering::Acquire) {
            return crate::py::asyncio::empty_future_into_asyncio(py);
        }

        let guard = self.disconnect_guard.clone();
        let state = self.disconnected.clone();
        crate::py::asyncio::future_into_asyncio_futlike(self.rt.clone(), py, async move {
            guard.wait().await;
            state.store(true, atomic::Ordering::Release);
            crate::py::asyncio::FutureResultToPy::None
        })
    }
}

#[pyclass(frozen, module = "granian._granian", name = "RSGIHTTPReader")]
pub(super) struct HTTPReader {
    rt: RuntimeRef,
    stream: Arc<AsyncMutex<Option<http_body_util::BodyStream<body::Incoming>>>>,
}

impl HTTPReader {
    fn new(rt: RuntimeRef, stream: Arc<AsyncMutex<Option<http_body_util::BodyStream<body::Incoming>>>>) -> Self {
        Self { rt, stream }
    }
}

#[pymethods]
impl HTTPReader {
    fn read(&self, cb_ok: Py<PyAny>, cb_err: Py<PyAny>) -> PyAbortHandle {
        let cbg = PyDropGuard::new(self.rt.clone(), (cb_ok, cb_err));
        let stream = self.stream.clone();
        let task = self.rt.spawn(async move {
            let guard = &mut stream.lock().await;
            if let Some(stream) = guard.as_mut() {
                match stream.next().await {
                    Some(Ok(buf)) => {
                        let chunk = buf.into_data().unwrap_or_default();
                        let eof = chunk.is_empty();
                        if eof {
                            _ = guard.take();
                        }
                        cbg.run(move |py, (cb_ok, cb_err)| {
                            _ = cb_ok.call1(py, (chunk, eof));
                            drop(cb_err);
                        });
                        return;
                    }
                    None => {
                        _ = guard.take();
                        cbg.run(move |py, (cb_ok, cb_err)| {
                            _ = cb_ok.call1(py, (body::Bytes::new(), true));
                            drop(cb_err);
                        });
                        return;
                    }
                    Some(Err(_)) => {
                        _ = guard.take();
                    }
                }
            }
            cbg.run(move |py, (cb_ok, cb_err)| {
                _ = cb_err.call0(py);
                drop(cb_ok);
            });
        });
        PyAbortHandle::new(task.abort_handle())
    }

    fn _read_asyncio<'p>(&self, py: Python<'p>) -> PyResult<Bound<'p, PyAny>> {
        let stream = self.stream.clone();
        crate::py::asyncio::future_into_asyncio_futlike(self.rt.clone(), py, async move {
            let guard = &mut *stream.lock().await;
            if let Some(stream) = guard.as_mut() {
                match stream.next().await {
                    Some(Ok(buf)) => {
                        let chunk = buf.into_data().unwrap_or_default();
                        let eof = chunk.is_empty();
                        if eof {
                            _ = guard.take();
                        }
                        return crate::py::asyncio::FutureResultToPy::BytesEof((chunk, eof));
                    }
                    None => {
                        _ = guard.take();
                        return crate::py::asyncio::FutureResultToPy::BytesEof((body::Bytes::new(), true));
                    }
                    Some(Err(_)) => {
                        _ = guard.take();
                    }
                }
            }
            crate::py::asyncio::FutureResultToPy::Err(errors::error_read!())
        })
    }
}

#[pyclass(frozen, module = "granian._granian", name = "RSGIHTTPWriter")]
pub(super) struct HTTPWriter {
    rt: RuntimeRef,
    stream: mpsc::Sender<anyhow::Result<body::Bytes>>,
    aborted: Arc<atomic::AtomicBool>,
}

impl HTTPWriter {
    fn new(rt: RuntimeRef, stream: mpsc::Sender<anyhow::Result<body::Bytes>>) -> Self {
        Self {
            rt,
            stream,
            aborted: Arc::new(atomic::AtomicBool::new(false)),
        }
    }

    #[inline(always)]
    fn write<T>(&self, py: Python, frame: T, cb_ok: Py<PyAny>, cb_err: Py<PyAny>) -> Option<PyAbortHandle>
    where
        bytes::Bytes: From<T>,
        T: Send + 'static,
    {
        if self.aborted.load(atomic::Ordering::Acquire) {
            _ = cb_err.call0(py);
            return None;
        }

        match self.stream.try_send(Ok(frame.into())) {
            Ok(()) => None,
            Err(mpsc::error::TrySendError::Full(frame)) => {
                let cbg = PyDropGuard::new(self.rt.clone(), (cb_ok, cb_err));
                let aborted = self.aborted.clone();
                let stream = self.stream.clone();
                let task = self.rt.spawn(async move {
                    if !aborted.load(atomic::Ordering::Acquire) && stream.send(frame).await.is_ok() {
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
                Some(PyAbortHandle::new(task.abort_handle()))
            }
            Err(_) => {
                _ = cb_err.call0(py);
                None
            }
        }
    }

    #[inline(always)]
    fn _write_asyncio<'p, T>(&self, py: Python<'p>, frame: T) -> PyResult<Bound<'p, PyAny>>
    where
        bytes::Bytes: From<T>,
        T: Send + 'static,
    {
        if self.aborted.load(atomic::Ordering::Acquire) {
            return crate::py::asyncio::err_future_into_asyncio(py, errors::error_stream!());
        }

        match self.stream.try_send(Ok(frame.into())) {
            Ok(()) => crate::py::asyncio::empty_future_into_asyncio(py),
            Err(mpsc::error::TrySendError::Full(frame)) => {
                let aborted = self.aborted.clone();
                let stream = self.stream.clone();

                crate::py::asyncio::future_into_asyncio_futlike(self.rt.clone(), py, async move {
                    if !aborted.load(atomic::Ordering::Acquire) && stream.send(frame).await.is_ok() {
                        return crate::py::asyncio::FutureResultToPy::None;
                    }
                    crate::py::asyncio::FutureResultToPy::Err(errors::error_stream!())
                })
            }
            Err(_) => crate::py::asyncio::err_future_into_asyncio(py, errors::error_stream!()),
        }
    }
}

#[pymethods]
impl HTTPWriter {
    fn write_bytes(&self, py: Python, data: Cow<[u8]>, cb_ok: Py<PyAny>, cb_err: Py<PyAny>) -> Option<PyAbortHandle> {
        let bdata: Box<[u8]> = data.into();
        self.write(py, bdata, cb_ok, cb_err)
    }

    fn write_str(&self, py: Python, data: String, cb_ok: Py<PyAny>, cb_err: Py<PyAny>) -> Option<PyAbortHandle> {
        self.write(py, data, cb_ok, cb_err)
    }

    fn abort(&self) -> bool {
        if self.aborted.swap(true, atomic::Ordering::AcqRel) {
            return false;
        }
        let stream = self.stream.clone();
        self.rt.spawn(async move {
            _ = stream.send(Err(anyhow::anyhow!("Response stream aborted"))).await;
        });
        true
    }

    fn _write_asyncio_bytes<'p>(&self, py: Python<'p>, data: Cow<[u8]>) -> PyResult<Bound<'p, PyAny>> {
        let bdata: Box<[u8]> = data.into();
        self._write_asyncio(py, bdata)
    }

    fn _write_asyncio_str<'p>(&self, py: Python<'p>, data: String) -> PyResult<Bound<'p, PyAny>> {
        self._write_asyncio(py, data)
    }
}

#[pyclass(frozen, module = "granian._granian", name = "RSGIWebsocketProtocol")]
pub(crate) struct WebsocketProtocol {
    rt: RuntimeRef,
    tx: Mutex<Option<oneshot::Sender<WebsocketDetachedTransport>>>,
    disconnect_guard: Arc<Notify>,
    websocket: Arc<AsyncMutex<HyperWebsocket>>,
    upgrade: RwLock<Option<UpgradeData>>,
    transport: Arc<AsyncMutex<Option<WSTxStream>>>,
    close_code: Arc<atomic::AtomicU16>,
}

impl WebsocketProtocol {
    pub fn new(
        rt: RuntimeRef,
        tx: oneshot::Sender<WebsocketDetachedTransport>,
        websocket: HyperWebsocket,
        upgrade: UpgradeData,
        disconnect_guard: Arc<Notify>,
    ) -> Self {
        Self {
            rt,
            tx: Mutex::new(Some(tx)),
            disconnect_guard,
            websocket: Arc::new(AsyncMutex::new(websocket)),
            upgrade: RwLock::new(Some(upgrade)),
            transport: Arc::new(AsyncMutex::new(None)),
            close_code: Arc::new(atomic::AtomicU16::new(0)),
        }
    }

    fn consumed(&self) -> bool {
        self.upgrade.read().unwrap().is_none()
    }
}

#[pymethods]
impl WebsocketProtocol {
    #[pyo3(signature = (status=None))]
    pub fn close(&self, status: Option<i32>) {
        if let Some(tx) = self.tx.lock().unwrap().take() {
            let transport = self.transport.clone();
            let consumed = self.consumed();
            let code = self.close_code.load(atomic::Ordering::Acquire);

            self.rt.spawn(async move {
                let mut handle = None;
                let mut transport = transport.lock().await;
                if let Some(transport) = transport.take() {
                    handle = Some(transport);
                }

                let _ = tx.send((status.unwrap_or(403), code, consumed, handle));
            });
        }
    }

    fn accept(&self, cb_ok: Py<PyAny>, cb_err: Py<PyAny>) -> PyResult<PyAbortHandle> {
        let Some(mut upgrade) = self.upgrade.write().unwrap().take() else {
            return errors::error_proto!();
        };
        let rth = self.rt.clone();
        let cbg = PyDropGuard::new(self.rt.clone(), (cb_ok, cb_err));
        let dg = self.disconnect_guard.clone();
        let transport = self.websocket.clone();
        let itransport = self.transport.clone();
        let close_code = self.close_code.clone();

        let task = self.rt.spawn(async move {
            let mut ws = transport.lock().await;
            if let Ok(()) = upgrade.send(None, None, None).await
                && let Ok(stream) = (&mut *ws).await
            {
                let (stx, srx) = stream.split();
                {
                    let mut guard = itransport.lock().await;
                    *guard = Some(stx);
                }
                let rthr = rth.clone();
                let rthw = rth;
                cbg.run(move |py, (cb_ok, cb_err)| {
                    _ = cb_ok.call1(
                        py,
                        (
                            WebsocketReader::new(rthr, dg, srx),
                            WebsocketWriter::new(rthw, itransport, close_code),
                        ),
                    );
                    drop(cb_err);
                });
                return;
            }
            cbg.run(move |py, (cb_ok, cb_err)| {
                _ = cb_err.call0(py);
                drop(cb_ok);
            });
        });
        Ok(PyAbortHandle::new(task.abort_handle()))
    }

    fn _accept_asyncio<'p>(&self, py: Python<'p>) -> PyResult<Bound<'p, PyAny>> {
        let Some(mut upgrade) = self.upgrade.write().unwrap().take() else {
            return errors::error_proto!();
        };
        let rth = self.rt.clone();
        let dg = self.disconnect_guard.clone();
        let transport = self.websocket.clone();
        let itransport = self.transport.clone();
        let close_code = self.close_code.clone();

        crate::py::asyncio::future_into_asyncio_futlike(self.rt.clone(), py, async move {
            let mut ws = transport.lock().await;
            if let Ok(()) = upgrade.send(None, None, None).await
                && let Ok(stream) = (&mut *ws).await
            {
                let (stx, srx) = stream.split();
                {
                    let mut guard = itransport.lock().await;
                    *guard = Some(stx);
                }
                let rthr = rth.clone();
                let rthw = rth.clone();
                return crate::py::asyncio::FutureResultToPy::RSGIWSAccept((
                    WebsocketReader::new(rthr, dg, srx),
                    WebsocketWriter::new(rthw, itransport, close_code),
                ));
            }
            crate::py::asyncio::FutureResultToPy::Err(errors::error_proto!())
        })
    }
}

#[pyclass(frozen, module = "granian._granian", name = "RSGIWebsocketReader")]
pub(crate) struct WebsocketReader {
    rt: RuntimeRef,
    dg: Arc<Notify>,
    stream: Arc<AsyncMutex<WSRxStream>>,
}

impl WebsocketReader {
    pub fn new(rt: RuntimeRef, dg: Arc<Notify>, stream: WSRxStream) -> Self {
        Self {
            rt,
            dg,
            stream: Arc::new(AsyncMutex::new(stream)),
        }
    }
}

#[pymethods]
impl WebsocketReader {
    fn read(&self, cb_ok: Py<PyAny>, cb_err: Py<PyAny>) -> PyAbortHandle {
        let cbg = PyDropGuard::new(self.rt.clone(), (cb_ok, cb_err));
        let transport = self.stream.clone();
        let dg = self.dg.clone();
        let task = self.rt.spawn(async move {
            if let Ok(mut stream) = transport.try_lock() {
                while let Some(recv) = tokio::select! {
                    biased;
                    recv = stream.next() => recv,
                    () = dg.notified() => Some(Err(tokio_tungstenite::tungstenite::Error::ConnectionClosed))
                } {
                    match recv {
                        Ok(Message::Ping(_) | Message::Pong(_)) => {}
                        Ok(message) => {
                            cbg.run(move |py, (cb_ok, cb_err)| {
                                _ = cb_ok.call1(py, (conversion::ws_message_into_py(py, message).unwrap(),));
                                drop(cb_err);
                            });
                            return;
                        }
                        _ => break,
                    }
                }
            }
            cbg.run(move |py, (cb_ok, cb_err)| {
                _ = cb_err.call0(py);
                drop(cb_ok);
            });
        });
        PyAbortHandle::new(task.abort_handle())
    }

    fn _read_asyncio<'p>(&self, py: Python<'p>) -> PyResult<Bound<'p, PyAny>> {
        let transport = self.stream.clone();
        let dg = self.dg.clone();

        crate::py::asyncio::future_into_asyncio_futlike(self.rt.clone(), py, async move {
            if let Ok(mut stream) = transport.try_lock() {
                while let Some(recv) = tokio::select! {
                    biased;
                    recv = stream.next() => recv,
                    () = dg.notified() => Some(Err(tokio_tungstenite::tungstenite::Error::ConnectionClosed)),
                } {
                    match recv {
                        Ok(Message::Ping(_) | Message::Pong(_)) => {}
                        Ok(message) => return crate::py::asyncio::FutureResultToPy::RSGIWSMessage(message),
                        _ => break,
                    }
                }
                return crate::py::asyncio::FutureResultToPy::Err(errors::error_stream!());
            }
            crate::py::asyncio::FutureResultToPy::Err(errors::error_proto!())
        })
    }
}

#[pyclass(frozen, module = "granian._granian", name = "RSGIWebsocketWriter")]
pub(crate) struct WebsocketWriter {
    rt: RuntimeRef,
    stream: Arc<AsyncMutex<Option<WSTxStream>>>,
    close_code: Arc<atomic::AtomicU16>,
}

impl WebsocketWriter {
    pub fn new(
        rt: RuntimeRef,
        stream: Arc<AsyncMutex<Option<WSTxStream>>>,
        close_code: Arc<atomic::AtomicU16>,
    ) -> Self {
        Self { rt, stream, close_code }
    }
}

#[pymethods]
impl WebsocketWriter {
    fn write_bytes(&self, data: Cow<[u8]>, cb_ok: Py<PyAny>, cb_err: Py<PyAny>) -> PyAbortHandle {
        let cbg = PyDropGuard::new(self.rt.clone(), (cb_ok, cb_err));
        let closed = self.close_code.load(atomic::Ordering::Acquire) != 0;
        let transport = self.stream.clone();
        let bdata: Box<[u8]> = data.into();
        let task = self.rt.spawn(async move {
            if !closed
                && let Some(stream) = &mut *(transport.lock().await)
                && let Ok(()) = stream.send(Message::Binary(body::Bytes::from(bdata))).await
            {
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
        PyAbortHandle::new(task.abort_handle())
    }

    fn write_str(&self, data: String, cb_ok: Py<PyAny>, cb_err: Py<PyAny>) -> PyAbortHandle {
        let cbg = PyDropGuard::new(self.rt.clone(), (cb_ok, cb_err));
        let closed = self.close_code.load(atomic::Ordering::Acquire) != 0;
        let transport = self.stream.clone();
        let task = self.rt.spawn(async move {
            if !closed
                && let Some(stream) = &mut *(transport.lock().await)
                && let Ok(()) = stream.send(data.into()).await
            {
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
        PyAbortHandle::new(task.abort_handle())
    }

    #[pyo3(signature = (code=1000))]
    fn close(&self, code: u16) {
        self.close_code.store(code, atomic::Ordering::Release);
    }

    fn _write_asyncio_bytes<'p>(&self, py: Python<'p>, data: Cow<[u8]>) -> PyResult<Bound<'p, PyAny>> {
        let closed = self.close_code.load(atomic::Ordering::Acquire) != 0;
        let transport = self.stream.clone();
        let bdata: Box<[u8]> = data.into();
        crate::py::asyncio::future_into_asyncio_futlike(self.rt.clone(), py, async move {
            if !closed
                && let Some(stream) = &mut *(transport.lock().await)
                && let Ok(()) = stream.send(Message::Binary(body::Bytes::from(bdata))).await
            {
                return crate::py::asyncio::FutureResultToPy::None;
            }
            crate::py::asyncio::FutureResultToPy::Err(errors::error_stream!())
        })
    }

    fn _write_asyncio_str<'p>(&self, py: Python<'p>, data: String) -> PyResult<Bound<'p, PyAny>> {
        let closed = self.close_code.load(atomic::Ordering::Acquire) != 0;
        let transport = self.stream.clone();
        crate::py::asyncio::future_into_asyncio_futlike(self.rt.clone(), py, async move {
            if !closed
                && let Some(stream) = &mut *(transport.lock().await)
                && let Ok(()) = stream.send(data.into()).await
            {
                return crate::py::asyncio::FutureResultToPy::None;
            }
            crate::py::asyncio::FutureResultToPy::Err(errors::error_stream!())
        })
    }
}
