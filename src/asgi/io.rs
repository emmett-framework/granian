use anyhow::Result;
use futures::{StreamExt, TryStreamExt, sink::SinkExt};
use http_body_util::BodyExt;
use hyper::{
    Response, StatusCode, body,
    header::{CONTENT_TYPE as HK_CONTENT_TYPE, HeaderMap, HeaderName, HeaderValue, SERVER as HK_SERVER},
};
use pyo3::{
    prelude::*,
    pybacked::PyBackedBytes,
    types::{PyDict, PyTuple},
};
use std::{
    borrow::Cow,
    sync::{Arc, Mutex, atomic},
};
use tokio::{
    fs::File,
    sync::{Mutex as AsyncMutex, Notify, SetOnce, mpsc, oneshot},
};
use tokio_tungstenite::tungstenite::{Message, protocol::frame as wsframe};
use tokio_util::io::ReaderStream;

use super::{
    errors::{UnsupportedASGIMessage, error_flow, error_message},
    types::ASGIMessageType,
};
use crate::{
    http::{HTTPResponse, HTTPResponseBody, HV_SERVER, response_404, response_500},
    py::interop::{PyAbortHandle, PyDropGuard},
    runtime::{Runtime, RuntimeRef},
    utils::ResponseBodyStream,
    ws::{HyperWebsocket, UpgradeData, WSRxStream, WSTxStream},
};

const EMPTY_BYTES: Cow<[u8]> = Cow::Borrowed(b"");
const EMPTY_STRING: String = String::new();
static WS_SUBPROTO_HNAME: &str = "Sec-WebSocket-Protocol";

#[pyclass(frozen, module = "granian._granian")]
pub(crate) struct ASGIHTTPProtocol {
    rt: RuntimeRef,
    tx: Mutex<Option<oneshot::Sender<HTTPResponse>>>,
    disconnect_guard: Arc<SetOnce<()>>,
    request_body: Arc<AsyncMutex<Option<http_body_util::BodyStream<body::Incoming>>>>,
    response_started: atomic::AtomicBool,
    response_chunked: atomic::AtomicBool,
    response_intent: Mutex<Option<(u16, HeaderMap)>>,
    body_tx: Mutex<Option<mpsc::Sender<Result<body::Bytes>>>>,
    flow_rx_exhausted: Arc<atomic::AtomicBool>,
    flow_rx_closed: Arc<atomic::AtomicBool>,
    flow_tx_waiter: Arc<SetOnce<()>>,
    sent_response_code: Arc<atomic::AtomicU16>,
}

impl ASGIHTTPProtocol {
    pub fn new(
        rt: RuntimeRef,
        disconnect_guard: Arc<SetOnce<()>>,
        body: hyper::body::Incoming,
        tx: oneshot::Sender<HTTPResponse>,
    ) -> Self {
        Self {
            rt,
            tx: Mutex::new(Some(tx)),
            disconnect_guard,
            request_body: Arc::new(AsyncMutex::new(Some(http_body_util::BodyStream::new(body)))),
            response_started: false.into(),
            response_chunked: false.into(),
            response_intent: Mutex::new(None),
            body_tx: Mutex::new(None),
            flow_rx_exhausted: Arc::new(atomic::AtomicBool::new(false)),
            flow_rx_closed: Arc::new(atomic::AtomicBool::new(false)),
            flow_tx_waiter: Arc::new(SetOnce::new()),
            sent_response_code: Arc::new(atomic::AtomicU16::new(500)),
        }
    }

    #[inline(always)]
    fn send_response(&self, status: u16, headers: HeaderMap<HeaderValue>, body: HTTPResponseBody) {
        if let Some(tx) = self.tx.lock().unwrap().take() {
            let mut res = Response::new(body);
            *res.status_mut() = hyper::StatusCode::from_u16(status).unwrap();
            *res.headers_mut() = headers;
            let _ = tx.send(res);
            self.sent_response_code.store(status, atomic::Ordering::Relaxed);
        }
    }

    #[inline]
    fn send_body<'p>(
        &self,
        py: Python<'p>,
        tx: mpsc::Sender<Result<body::Bytes>>,
        body: Box<[u8]>,
        close: bool,
    ) -> PyResult<Bound<'p, PyAny>> {
        let frame = body.into();
        match tx.try_send(Ok(frame)) {
            Ok(()) => {
                if close {
                    _ = self.flow_tx_waiter.set(());
                }
            }
            Err(mpsc::error::TrySendError::Full(frame)) => {
                let tx_waiter = self.flow_tx_waiter.clone();
                let rx_closed = self.flow_rx_closed.clone();

                return crate::py::asyncio::future_into_asyncio_futlike(self.rt.clone(), py, async move {
                    match tx.send(frame).await {
                        Ok(()) => {
                            if close {
                                _ = tx_waiter.set(());
                            }
                        }
                        Err(err) => {
                            if !rx_closed.load(atomic::Ordering::Acquire) {
                                log::info!("ASGI transport error: {err:?}");
                            }
                            _ = tx_waiter.set(());
                        }
                    }
                    crate::py::asyncio::FutureResultToPy::None
                });
            }
            Err(err) => {
                if !self.flow_rx_closed.load(atomic::Ordering::Acquire) {
                    log::info!("ASGI transport error: {err:?}");
                }
                _ = self.flow_tx_waiter.set(());
            }
        }

        crate::py::asyncio::empty_future_into_asyncio(py)
    }

    #[inline]
    fn send_body_cb(
        &self,
        tx: mpsc::Sender<Result<body::Bytes>>,
        body: Box<[u8]>,
        close: bool,
        cb: Py<PyAny>,
    ) -> Option<PyAbortHandle> {
        let frame = body.into();
        match tx.try_send(Ok(frame)) {
            Ok(()) => {
                if close {
                    _ = self.flow_tx_waiter.set(());
                }
            }
            Err(mpsc::error::TrySendError::Full(frame)) => {
                let cbg = PyDropGuard::new(self.rt.clone(), cb);
                let tx_waiter = self.flow_tx_waiter.clone();
                let rx_closed = self.flow_rx_closed.clone();

                let task = self.rt.spawn(async move {
                    match tx.send(frame).await {
                        Ok(()) => {
                            if close {
                                _ = tx_waiter.set(());
                            }
                        }
                        Err(err) => {
                            if !rx_closed.load(atomic::Ordering::Acquire) {
                                log::info!("ASGI transport error: {err:?}");
                            }
                            _ = tx_waiter.set(());
                        }
                    }
                    cbg.run(move |py, cb| {
                        _ = cb.call0(py);
                    });
                });
                return Some(PyAbortHandle::new(task.abort_handle()));
            }
            Err(err) => {
                if !self.flow_rx_closed.load(atomic::Ordering::Acquire) {
                    log::info!("ASGI transport error: {err:?}");
                }
                _ = self.flow_tx_waiter.set(());
            }
        }

        None
    }

    pub fn tx(&self) -> Option<oneshot::Sender<HTTPResponse>> {
        _ = self.request_body.try_lock().map(|mut guard| guard.take());
        if let Some(stream) = self.body_tx.lock().unwrap().take() {
            self.rt.spawn(async move {
                _ = stream.send(Err(anyhow::anyhow!("Closed with outstanding data"))).await;
            });
        }
        self.tx.lock().unwrap().take()
    }
}

#[pymethods]
impl ASGIHTTPProtocol {
    fn receive<'p>(&self, py: Python<'p>) -> PyResult<Bound<'p, PyAny>> {
        if self.flow_rx_closed.load(atomic::Ordering::Acquire) {
            return crate::py::asyncio::done_future_into_asyncio(
                py,
                super::conversion::message_into_py(py, ASGIMessageType::HTTPDisconnect).map(Bound::unbind),
            );
        }

        if self.flow_rx_exhausted.load(atomic::Ordering::Acquire) {
            let guard_tx = self.flow_tx_waiter.clone();
            let guard_disconnect = self.disconnect_guard.clone();
            let disconnected = self.flow_rx_closed.clone();
            return crate::py::asyncio::future_into_asyncio_futlike(self.rt.clone(), py, async move {
                tokio::select! {
                    () = guard_tx.wait() => {},
                    () = guard_disconnect.wait() => disconnected.store(true, atomic::Ordering::Release),
                }
                crate::py::asyncio::FutureResultToPy::ASGIMessage(ASGIMessageType::HTTPDisconnect)
            });
        }

        let body_ref = self.request_body.clone();
        let guard_tx = self.flow_tx_waiter.clone();
        let guard_disconnect = self.disconnect_guard.clone();
        let exhausted = self.flow_rx_exhausted.clone();
        let disconnected = self.flow_rx_closed.clone();
        crate::py::asyncio::future_into_asyncio_futlike(self.rt.clone(), py, async move {
            let mut guard_body = body_ref.lock().await;
            let mut more_body = false;

            let chunk = match guard_body.as_mut() {
                Some(body) => {
                    tokio::select! {
                        biased;
                        frame = body.next() => match frame {
                            Some(Ok(buf)) => {
                                more_body = true;
                                Some(buf.into_data().unwrap_or_default())
                            }
                            Some(Err(_)) => None,
                            _ => Some(body::Bytes::new()),
                        },
                        () = guard_disconnect.wait() => {
                            disconnected.store(true, atomic::Ordering::Release);
                            None
                        }
                    }
                }
                None => None,
            };
            if !more_body {
                exhausted.store(true, atomic::Ordering::Release);
                _ = guard_body.take();
            }

            match chunk {
                Some(data) => crate::py::asyncio::FutureResultToPy::ASGIMessage(ASGIMessageType::HTTPRequestBody((
                    data, more_body,
                ))),
                _ => {
                    _ = guard_tx.set(());
                    crate::py::asyncio::FutureResultToPy::ASGIMessage(ASGIMessageType::HTTPDisconnect)
                }
            }
        })
    }

    fn _receive_cb(&self, py: Python, cb: Py<PyAny>) -> PyResult<Option<PyAbortHandle>> {
        if self.flow_rx_closed.load(atomic::Ordering::Acquire) {
            cb.call1(
                py,
                (super::conversion::message_into_py(py, ASGIMessageType::HTTPDisconnect)?,),
            )?;
            return Ok(None);
        }

        let cbg = PyDropGuard::new(self.rt.clone(), cb);

        if self.flow_rx_exhausted.load(atomic::Ordering::Acquire) {
            let guard_tx = self.flow_tx_waiter.clone();
            let guard_disconnect = self.disconnect_guard.clone();
            let disconnected = self.flow_rx_closed.clone();
            let task = self.rt.spawn(async move {
                tokio::select! {
                    () = guard_tx.wait() => {},
                    () = guard_disconnect.wait() => disconnected.store(true, atomic::Ordering::Release),
                }
                cbg.run(move |py, cb| {
                    _ = cb.call1(
                        py,
                        (super::conversion::message_into_py(py, ASGIMessageType::HTTPDisconnect).unwrap(),),
                    );
                });
            });
            return Ok(Some(PyAbortHandle::new(task.abort_handle())));
        }

        let body_ref = self.request_body.clone();
        let guard_tx = self.flow_tx_waiter.clone();
        let guard_disconnect = self.disconnect_guard.clone();
        let exhausted = self.flow_rx_exhausted.clone();
        let disconnected = self.flow_rx_closed.clone();
        let task = self.rt.spawn(async move {
            let mut guard_body = body_ref.lock().await;
            let mut more_body = false;

            let chunk = match guard_body.as_mut() {
                Some(body) => {
                    tokio::select! {
                        biased;
                        frame = body.next() => match frame {
                            Some(Ok(buf)) => {
                                more_body = true;
                                Some(buf.into_data().unwrap_or_default())
                            }
                            Some(Err(_)) => None,
                            _ => Some(body::Bytes::new()),
                        },
                        () = guard_disconnect.wait() => {
                            disconnected.store(true, atomic::Ordering::Release);
                            None
                        }
                    }
                }
                None => None,
            };
            if !more_body {
                exhausted.store(true, atomic::Ordering::Release);
                _ = guard_body.take();
            }

            let message = match chunk {
                Some(data) => ASGIMessageType::HTTPRequestBody((data, more_body)),
                _ => {
                    _ = guard_tx.set(());
                    ASGIMessageType::HTTPDisconnect
                }
            };
            cbg.run(move |py, cb| {
                _ = cb.call1(py, (super::conversion::message_into_py(py, message).unwrap(),));
            });
        });
        Ok(Some(PyAbortHandle::new(task.abort_handle())))
    }

    fn send<'p>(&self, py: Python<'p>, data: &Bound<'p, PyDict>) -> PyResult<Bound<'p, PyAny>> {
        match adapt_message_type(py, data) {
            Ok(ASGIMessageType::HTTPResponseStart(intent)) => {
                if self
                    .response_started
                    .compare_exchange(false, true, atomic::Ordering::Relaxed, atomic::Ordering::Relaxed)
                    .is_err()
                {
                    return error_flow!("Response already started");
                }

                // NOTE: we could definitely avoid this check, and always start a streamed response
                //       and thus get rid of the whole `response_chunked` thing.
                //       But that seems to be ~4% slower when the app actually just want to send 1 msg.
                if !intent
                    .1
                    .get(HK_CONTENT_TYPE)
                    .is_some_and(|hv| hv.as_bytes().starts_with(b"text/event-stream"))
                {
                    let mut response_intent = self.response_intent.lock().unwrap();
                    *response_intent = Some(intent);
                    return crate::py::asyncio::empty_future_into_asyncio(py);
                }

                self.response_chunked.store(true, atomic::Ordering::Relaxed);
                let (status, headers) = intent;
                let (body_tx, body_stream) = ResponseBodyStream::new(self.disconnect_guard.clone());
                *self.body_tx.lock().unwrap() = Some(body_tx.clone());
                self.send_response(status, headers, BodyExt::boxed(body_stream));
                crate::py::asyncio::empty_future_into_asyncio(py)
            }
            Ok(ASGIMessageType::HTTPResponseBody((body, more))) => {
                match (
                    self.response_started.load(atomic::Ordering::Relaxed),
                    more,
                    self.response_chunked.load(atomic::Ordering::Relaxed),
                ) {
                    (true, false, false) => match self.response_intent.lock().unwrap().take() {
                        Some((status, headers)) => {
                            self.send_response(
                                status,
                                headers,
                                http_body_util::Full::new(body::Bytes::from(body))
                                    .map_err(std::convert::Into::into)
                                    .boxed(),
                            );
                            _ = self.flow_tx_waiter.set(());
                            crate::py::asyncio::empty_future_into_asyncio(py)
                        }
                        _ => error_flow!("Response already finished"),
                    },
                    (true, true, false) => match self.response_intent.lock().unwrap().take() {
                        Some((status, headers)) => {
                            self.response_chunked.store(true, atomic::Ordering::Relaxed);
                            let (body_tx, body_stream) = ResponseBodyStream::new(self.disconnect_guard.clone());
                            *self.body_tx.lock().unwrap() = Some(body_tx.clone());
                            self.send_response(status, headers, BodyExt::boxed(body_stream));
                            self.send_body(py, body_tx, body, false)
                        }
                        _ => error_flow!("Response already finished"),
                    },
                    (true, true, true) => match &*self.body_tx.lock().unwrap() {
                        Some(tx) => self.send_body(py, tx.clone(), body, false),
                        _ => error_flow!("Transport not initialized or closed"),
                    },
                    (true, false, true) => match self.body_tx.lock().unwrap().take() {
                        Some(tx) => match body.is_empty() {
                            false => self.send_body(py, tx, body, true),
                            true => {
                                _ = self.flow_tx_waiter.set(());
                                crate::py::asyncio::empty_future_into_asyncio(py)
                            }
                        },
                        _ => error_flow!("Transport not initialized or closed"),
                    },
                    _ => error_flow!("Response not started"),
                }
            }
            Ok(ASGIMessageType::HTTPResponseFile(file_path)) => match (
                self.response_started.load(atomic::Ordering::Relaxed),
                self.tx.lock().unwrap().take(),
            ) {
                (true, Some(tx)) => {
                    let (status, headers) = self.response_intent.lock().unwrap().take().unwrap();
                    // FIXME: to store the actual status in case of 404 this should be re-implemented taking
                    //        into account the following async flow (we return empty future to avoid waiting)
                    self.sent_response_code.store(status, atomic::Ordering::Relaxed);
                    self.rt.spawn(async move {
                        let res = match File::open(&file_path).await {
                            Ok(file) => {
                                let stream = ReaderStream::with_capacity(file, 131_072);
                                let stream_body = http_body_util::StreamBody::new(stream.map_ok(body::Frame::data));
                                let mut res =
                                    Response::new(BodyExt::map_err(stream_body, std::convert::Into::into).boxed());
                                *res.status_mut() = StatusCode::from_u16(status).unwrap();
                                *res.headers_mut() = headers;
                                res
                            }
                            Err(_) => {
                                log::info!("Cannot open file {file_path}");
                                response_404()
                            }
                        };
                        let _ = tx.send(res);
                    });
                    _ = self.flow_tx_waiter.set(());
                    crate::py::asyncio::empty_future_into_asyncio(py)
                }
                _ => error_flow!("Response not started"),
            },
            Err(err) => Err(err.into()),
            _ => error_message!(),
        }
    }

    fn _send_cb(&self, py: Python, data: &Bound<PyDict>, cb: Py<PyAny>) -> PyResult<Option<PyAbortHandle>> {
        match adapt_message_type(py, data) {
            Ok(ASGIMessageType::HTTPResponseStart(intent)) => {
                if self
                    .response_started
                    .compare_exchange(false, true, atomic::Ordering::Relaxed, atomic::Ordering::Relaxed)
                    .is_err()
                {
                    return error_flow!("Response already started");
                }

                if !intent
                    .1
                    .get(HK_CONTENT_TYPE)
                    .is_some_and(|hv| hv.as_bytes().starts_with(b"text/event-stream"))
                {
                    let mut response_intent = self.response_intent.lock().unwrap();
                    *response_intent = Some(intent);
                    return Ok(None);
                }

                self.response_chunked.store(true, atomic::Ordering::Relaxed);
                let (status, headers) = intent;
                let (body_tx, body_stream) = ResponseBodyStream::new(self.disconnect_guard.clone());
                *self.body_tx.lock().unwrap() = Some(body_tx.clone());
                self.send_response(status, headers, BodyExt::boxed(body_stream));
                Ok(None)
            }
            Ok(ASGIMessageType::HTTPResponseBody((body, more))) => {
                match (
                    self.response_started.load(atomic::Ordering::Relaxed),
                    more,
                    self.response_chunked.load(atomic::Ordering::Relaxed),
                ) {
                    (true, false, false) => match self.response_intent.lock().unwrap().take() {
                        Some((status, headers)) => {
                            self.send_response(
                                status,
                                headers,
                                http_body_util::Full::new(body::Bytes::from(body))
                                    .map_err(std::convert::Into::into)
                                    .boxed(),
                            );
                            _ = self.flow_tx_waiter.set(());
                            Ok(None)
                        }
                        _ => error_flow!("Response already finished"),
                    },
                    (true, true, false) => match self.response_intent.lock().unwrap().take() {
                        Some((status, headers)) => {
                            self.response_chunked.store(true, atomic::Ordering::Relaxed);
                            let (body_tx, body_stream) = ResponseBodyStream::new(self.disconnect_guard.clone());
                            *self.body_tx.lock().unwrap() = Some(body_tx.clone());
                            self.send_response(status, headers, BodyExt::boxed(body_stream));
                            Ok(self.send_body_cb(body_tx, body, false, cb))
                        }
                        _ => error_flow!("Response already finished"),
                    },
                    (true, true, true) => match &*self.body_tx.lock().unwrap() {
                        Some(tx) => Ok(self.send_body_cb(tx.clone(), body, false, cb)),
                        _ => error_flow!("Transport not initialized or closed"),
                    },
                    (true, false, true) => match self.body_tx.lock().unwrap().take() {
                        Some(tx) => match body.is_empty() {
                            false => Ok(self.send_body_cb(tx, body, true, cb)),
                            true => {
                                _ = self.flow_tx_waiter.set(());
                                Ok(None)
                            }
                        },
                        _ => error_flow!("Transport not initialized or closed"),
                    },
                    _ => error_flow!("Response not started"),
                }
            }
            Ok(ASGIMessageType::HTTPResponseFile(file_path)) => match (
                self.response_started.load(atomic::Ordering::Relaxed),
                self.tx.lock().unwrap().take(),
            ) {
                (true, Some(tx)) => {
                    let (status, headers) = self.response_intent.lock().unwrap().take().unwrap();
                    self.sent_response_code.store(status, atomic::Ordering::Relaxed);
                    self.rt.spawn(async move {
                        let res = match File::open(&file_path).await {
                            Ok(file) => {
                                let stream = ReaderStream::with_capacity(file, 131_072);
                                let stream_body = http_body_util::StreamBody::new(stream.map_ok(body::Frame::data));
                                let mut res =
                                    Response::new(BodyExt::map_err(stream_body, std::convert::Into::into).boxed());
                                *res.status_mut() = StatusCode::from_u16(status).unwrap();
                                *res.headers_mut() = headers;
                                res
                            }
                            Err(_) => {
                                log::info!("Cannot open file {file_path}");
                                response_404()
                            }
                        };
                        let _ = tx.send(res);
                    });
                    _ = self.flow_tx_waiter.set(());
                    Ok(None)
                }
                _ => error_flow!("Response not started"),
            },
            Err(err) => Err(err.into()),
            _ => error_message!(),
        }
    }

    fn _close(&self) {
        if let Some(tx) = self.tx() {
            _ = tx.send(response_500());
        }
    }

    #[getter(sent_response_code)]
    fn get_sent_response_code(&self) -> u16 {
        self.sent_response_code.load(atomic::Ordering::Relaxed)
    }
}

pub(crate) struct WebsocketDetachedTransport {
    pub consumed: bool,
    rx: Option<WSRxStream>,
    tx: Option<WSTxStream>,
    closeframe: Option<wsframe::CloseFrame>,
}

impl WebsocketDetachedTransport {
    pub fn new(
        consumed: bool,
        rx: Option<WSRxStream>,
        tx: Option<WSTxStream>,
        closeframe: Option<wsframe::CloseFrame>,
    ) -> Self {
        Self {
            consumed,
            rx,
            tx,
            closeframe,
        }
    }

    pub async fn close(&mut self) {
        if let Some(mut tx) = self.tx.take() {
            if let Some(frame) = self.closeframe.take() {
                _ = tx.send(Message::Close(Some(frame))).await;
            }
            if let Err(err) = tx.close().await {
                log::info!("Failed to close websocket with error {err:?}");
            }
        }
        drop(self.rx.take());
    }
}

#[pyclass(frozen, module = "granian._granian")]
pub(crate) struct ASGIWebsocketProtocol {
    rt: RuntimeRef,
    tx: Mutex<Option<oneshot::Sender<WebsocketDetachedTransport>>>,
    disconnect_guard: Arc<Notify>,
    websocket: Mutex<Option<HyperWebsocket>>,
    upgrade: Mutex<Option<UpgradeData>>,
    response_intent: Mutex<Option<(u16, HeaderMap)>>,
    ws_rx: Arc<AsyncMutex<Option<WSRxStream>>>,
    ws_tx: Arc<AsyncMutex<Option<WSTxStream>>>,
    init_rx: atomic::AtomicBool,
    init_tx: Arc<atomic::AtomicBool>,
    init_event: Arc<Notify>,
    closed: Arc<atomic::AtomicBool>,
    abort_guard: Arc<SetOnce<()>>,
}

impl ASGIWebsocketProtocol {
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
            websocket: Mutex::new(Some(websocket)),
            upgrade: Mutex::new(Some(upgrade)),
            response_intent: Mutex::new(None),
            ws_rx: Arc::new(AsyncMutex::new(None)),
            ws_tx: Arc::new(AsyncMutex::new(None)),
            init_rx: false.into(),
            init_tx: Arc::new(false.into()),
            init_event: Arc::new(Notify::new()),
            closed: Arc::new(false.into()),
            abort_guard: Arc::new(SetOnce::new()),
        }
    }

    #[inline(always)]
    fn accept<'p>(&self, py: Python<'p>, subproto: Option<String>) -> PyResult<Bound<'p, PyAny>> {
        let upgrade = self.upgrade.lock().unwrap().take();
        let websocket = self.websocket.lock().unwrap().take();
        let accepted = self.init_tx.clone();
        let accept_notify = self.init_event.clone();
        let closed = self.closed.clone();
        let rx = self.ws_rx.clone();
        let tx = self.ws_tx.clone();

        crate::py::asyncio::future_into_asyncio_futlike(self.rt.clone(), py, async move {
            if let Some(mut upgrade) = upgrade {
                let mut upgrade_headers = HeaderMap::new();
                if let Some(v) = subproto {
                    upgrade_headers.append(WS_SUBPROTO_HNAME, HeaderValue::from_str(&v).unwrap());
                }
                if (upgrade.send(None, Some(upgrade_headers), None).await).is_ok()
                    && let Some(websocket) = websocket
                    && let Ok(stream) = websocket.await
                {
                    let mut wtx = tx.lock().await;
                    let mut wrx = rx.lock().await;
                    let (tx, rx) = stream.split();
                    *wtx = Some(tx);
                    *wrx = Some(rx);
                    drop(wrx);
                    accepted.store(true, atomic::Ordering::Release);
                    accept_notify.notify_one();
                    return crate::py::asyncio::FutureResultToPy::None;
                }

                // connection was closed before upgrade
                closed.store(true, atomic::Ordering::Release);
                accepted.store(true, atomic::Ordering::Release);
                accept_notify.notify_one();
                return crate::py::asyncio::FutureResultToPy::None;
            }
            crate::py::asyncio::FutureResultToPy::Err(error_flow!("Connection already upgraded"))
        })
    }

    #[inline(always)]
    fn start_response<'p>(&self, py: Python<'p>, intent: (u16, HeaderMap)) -> PyResult<Bound<'p, PyAny>> {
        if self.consumed() {
            return crate::py::asyncio::err_future_into_asyncio(py, error_flow!("Connection already upgraded"));
        }

        let mut resp_intent = self.response_intent.lock().unwrap();
        if resp_intent.is_some() {
            return crate::py::asyncio::err_future_into_asyncio(py, error_flow!("Response already started"));
        }

        *resp_intent = Some(intent);
        crate::py::asyncio::empty_future_into_asyncio(py)
    }

    #[inline(always)]
    fn send_response<'p>(&self, py: Python<'p>, body: Box<[u8]>, more: bool) -> PyResult<Bound<'p, PyAny>> {
        if more {
            return crate::py::asyncio::err_future_into_asyncio(py, error_message!());
        }

        let intent = self.response_intent.lock().unwrap().take();
        if intent.is_none() {
            return crate::py::asyncio::err_future_into_asyncio(py, error_flow!("Response not initialised"));
        }

        if let Some(mut upgrade) = self.upgrade.lock().unwrap().take() {
            self.closed.store(true, atomic::Ordering::Release);
            return crate::py::asyncio::future_into_asyncio_futlike(self.rt.clone(), py, async move {
                let (status, headers) = intent.unwrap();
                //: ASGI spec 2.3 => no error
                _ = upgrade.send(Some(status), Some(headers), Some(body.into())).await;
                crate::py::asyncio::FutureResultToPy::None
            });
        }
        crate::py::asyncio::err_future_into_asyncio(py, error_flow!("Connection already upgraded"))
    }

    #[inline(always)]
    fn send_message<'p>(&self, py: Python<'p>, data: Message) -> PyResult<Bound<'p, PyAny>> {
        if self.closed.load(atomic::Ordering::Acquire) {
            //: ASGI spec 2.3 => no error
            return crate::py::asyncio::empty_future_into_asyncio(py);
        }

        let transport = self.ws_tx.clone();
        let closed = self.closed.clone();
        crate::py::asyncio::future_into_asyncio_futlike(self.rt.clone(), py, async move {
            if let Some(ws) = &mut *(transport.lock().await) {
                match ws.send(data).await {
                    Ok(()) => return crate::py::asyncio::FutureResultToPy::None,
                    _ => {
                        if closed.load(atomic::Ordering::Acquire) {
                            log::info!("Attempted to write to a closed websocket");
                            return crate::py::asyncio::FutureResultToPy::None;
                        }
                    }
                }
            }
            //: ASGI spec 2.3 => no error
            crate::py::asyncio::FutureResultToPy::None
        })
    }

    #[inline(always)]
    fn close<'p>(&self, py: Python<'p>, frame: Option<wsframe::CloseFrame>) -> PyResult<Bound<'p, PyAny>> {
        let init_ev = self.init_event.clone();
        let abort_ev = self.abort_guard.clone();
        let ws_rx = self.ws_rx.clone();
        let ws_tx = self.ws_tx.clone();
        self.closed.store(true, atomic::Ordering::Release);

        crate::py::asyncio::future_into_asyncio_futlike(self.rt.clone(), py, async move {
            if let Some(tx) = ws_tx.lock().await.take() {
                _ = abort_ev.set(());
                WebsocketDetachedTransport::new(true, ws_rx.lock().await.take(), Some(tx), frame)
                    .close()
                    .await;
            } else {
                init_ev.notify_one();
            }
            crate::py::asyncio::FutureResultToPy::None
        })
    }

    #[inline(always)]
    fn accept_cb(&self, subproto: Option<String>, cb: Py<PyAny>) -> PyResult<Option<PyAbortHandle>> {
        let upgrade = self.upgrade.lock().unwrap().take();
        let websocket = self.websocket.lock().unwrap().take();
        let Some(mut upgrade) = upgrade else {
            return error_flow!("Connection already upgraded");
        };
        let cbg = PyDropGuard::new(self.rt.clone(), cb);
        let accepted = self.init_tx.clone();
        let accept_notify = self.init_event.clone();
        let closed = self.closed.clone();
        let rx = self.ws_rx.clone();
        let tx = self.ws_tx.clone();

        let task = self.rt.spawn(async move {
            let mut upgrade_headers = HeaderMap::new();
            if let Some(v) = subproto {
                upgrade_headers.append(WS_SUBPROTO_HNAME, HeaderValue::from_str(&v).unwrap());
            }
            if (upgrade.send(None, Some(upgrade_headers), None).await).is_ok()
                && let Some(websocket) = websocket
                && let Ok(stream) = websocket.await
            {
                let mut wtx = tx.lock().await;
                let mut wrx = rx.lock().await;
                let (tx, rx) = stream.split();
                *wtx = Some(tx);
                *wrx = Some(rx);
                drop(wrx);
                accepted.store(true, atomic::Ordering::Release);
                accept_notify.notify_one();
            } else {
                // connection was closed before upgrade
                closed.store(true, atomic::Ordering::Release);
                accepted.store(true, atomic::Ordering::Release);
                accept_notify.notify_one();
            }
            cbg.run(move |py, cb| {
                _ = cb.call0(py);
            });
        });
        Ok(Some(PyAbortHandle::new(task.abort_handle())))
    }

    #[inline(always)]
    fn start_response_cb(&self, intent: (u16, HeaderMap)) -> PyResult<()> {
        if self.consumed() {
            return error_flow!("Connection already upgraded");
        }

        let mut resp_intent = self.response_intent.lock().unwrap();
        if resp_intent.is_some() {
            return error_flow!("Response already started");
        }

        *resp_intent = Some(intent);
        Ok(())
    }

    #[inline(always)]
    fn send_response_cb(&self, body: Box<[u8]>, more: bool, cb: Py<PyAny>) -> PyResult<Option<PyAbortHandle>> {
        if more {
            return error_message!();
        }

        let Some((status, headers)) = self.response_intent.lock().unwrap().take() else {
            return error_flow!("Response not initialised");
        };

        let Some(mut upgrade) = self.upgrade.lock().unwrap().take() else {
            return error_flow!("Connection already upgraded");
        };
        self.closed.store(true, atomic::Ordering::Release);
        let cbg = PyDropGuard::new(self.rt.clone(), cb);
        let task = self.rt.spawn(async move {
            //: ASGI spec 2.3 => no error
            _ = upgrade.send(Some(status), Some(headers), Some(body.into())).await;
            cbg.run(move |py, cb| {
                _ = cb.call0(py);
            });
        });
        Ok(Some(PyAbortHandle::new(task.abort_handle())))
    }

    #[inline(always)]
    fn send_message_cb(&self, data: Message, cb: Py<PyAny>) -> Option<PyAbortHandle> {
        if self.closed.load(atomic::Ordering::Acquire) {
            //: ASGI spec 2.3 => no error
            return None;
        }

        let cbg = PyDropGuard::new(self.rt.clone(), cb);
        let transport = self.ws_tx.clone();
        let closed = self.closed.clone();
        let task = self.rt.spawn(async move {
            if let Some(ws) = &mut *(transport.lock().await)
                && ws.send(data).await.is_err()
                && closed.load(atomic::Ordering::Acquire)
            {
                log::info!("Attempted to write to a closed websocket");
            }
            //: ASGI spec 2.3 => no error
            cbg.run(move |py, cb| {
                _ = cb.call0(py);
            });
        });
        Some(PyAbortHandle::new(task.abort_handle()))
    }

    #[inline(always)]
    fn close_cb(&self, frame: Option<wsframe::CloseFrame>, cb: Py<PyAny>) -> PyAbortHandle {
        let cbg = PyDropGuard::new(self.rt.clone(), cb);
        let init_ev = self.init_event.clone();
        let abort_ev = self.abort_guard.clone();
        let ws_rx = self.ws_rx.clone();
        let ws_tx = self.ws_tx.clone();
        self.closed.store(true, atomic::Ordering::Release);

        let task = self.rt.spawn(async move {
            if let Some(tx) = ws_tx.lock().await.take() {
                _ = abort_ev.set(());
                WebsocketDetachedTransport::new(true, ws_rx.lock().await.take(), Some(tx), frame)
                    .close()
                    .await;
            } else {
                init_ev.notify_one();
            }
            cbg.run(move |py, cb| {
                _ = cb.call0(py);
            });
        });
        PyAbortHandle::new(task.abort_handle())
    }

    fn consumed(&self) -> bool {
        self.upgrade.lock().unwrap().is_none()
    }

    pub fn tx(
        &self,
    ) -> (
        Option<oneshot::Sender<WebsocketDetachedTransport>>,
        WebsocketDetachedTransport,
    ) {
        self.closed.store(true, atomic::Ordering::Release);
        let ws_rx = self.ws_rx.try_lock().map_or(None, |mut guard| guard.take());
        let ws_tx = self.ws_tx.try_lock().map_or(None, |mut guard| guard.take());
        (
            self.tx.lock().unwrap().take(),
            WebsocketDetachedTransport::new(self.consumed(), ws_rx, ws_tx, None),
        )
    }
}

#[pymethods]
impl ASGIWebsocketProtocol {
    fn receive<'p>(&self, py: Python<'p>) -> PyResult<Bound<'p, PyAny>> {
        // if it's the first `receive` call, return the connect message
        if self
            .init_rx
            .compare_exchange(false, true, atomic::Ordering::Relaxed, atomic::Ordering::Relaxed)
            .is_ok()
        {
            return crate::py::asyncio::done_future_into_asyncio(
                py,
                super::conversion::message_into_py(py, ASGIMessageType::WSConnect).map(Bound::unbind),
            );
        }

        let accepted = self.init_tx.clone();
        let accepted_ev = self.init_event.clone();
        let closed = self.closed.clone();
        let transport = self.ws_rx.clone();
        let guard_abort = self.abort_guard.clone();
        let guard_disconnect = self.disconnect_guard.clone();

        crate::py::asyncio::future_into_asyncio_futlike(self.rt.clone(), py, async move {
            if !accepted.load(atomic::Ordering::Acquire) && !closed.load(atomic::Ordering::Acquire) {
                // need to wait for the protocol to send the accept message and init transport
                accepted_ev.notified().await;
            }

            if let Some(ws) = &mut *(transport.lock().await) {
                while let Some(recv) = tokio::select! {
                    biased;
                    recv = ws.next() => recv,
                    () = guard_disconnect.notified() => Some(Err(tokio_tungstenite::tungstenite::Error::ConnectionClosed)),
                    () = guard_abort.wait() => Some(Err(tokio_tungstenite::tungstenite::Error::ConnectionClosed)),
                } {
                    match recv {
                        Ok(Message::Ping(_) | Message::Pong(_)) => {}
                        Ok(message @ Message::Close(_)) => {
                            closed.store(true, atomic::Ordering::Release);
                            return crate::py::asyncio::FutureResultToPy::ASGIWSMessage(message);
                        }
                        Ok(message) => return crate::py::asyncio::FutureResultToPy::ASGIWSMessage(message),
                        _ => {
                            // treat any recv error as a disconnection
                            closed.store(true, atomic::Ordering::Release);
                            return crate::py::asyncio::FutureResultToPy::ASGIWSMessage(Message::Close(None));
                        }
                    }
                }
            }

            if closed.load(atomic::Ordering::Acquire) {
                return crate::py::asyncio::FutureResultToPy::ASGIWSMessage(Message::Close(None));
            }

            crate::py::asyncio::FutureResultToPy::Err(error_flow!("Transport not initialized or closed"))
        })
    }

    fn _receive_cb(&self, py: Python, cb: Py<PyAny>) -> PyResult<Option<PyAbortHandle>> {
        // if it's the first `receive` call, return the connect message
        if self
            .init_rx
            .compare_exchange(false, true, atomic::Ordering::Relaxed, atomic::Ordering::Relaxed)
            .is_ok()
        {
            cb.call1(
                py,
                (super::conversion::message_into_py(py, ASGIMessageType::WSConnect)?,),
            )?;
            return Ok(None);
        }

        let cbg = PyDropGuard::new(self.rt.clone(), cb);
        let accepted = self.init_tx.clone();
        let accepted_ev = self.init_event.clone();
        let closed = self.closed.clone();
        let transport = self.ws_rx.clone();
        let guard_abort = self.abort_guard.clone();
        let guard_disconnect = self.disconnect_guard.clone();

        let task = self.rt.spawn(async move {
            if !accepted.load(atomic::Ordering::Acquire) && !closed.load(atomic::Ordering::Acquire) {
                // need to wait for the protocol to send the accept message and init transport
                accepted_ev.notified().await;
            }

            if let Some(ws) = &mut *(transport.lock().await) {
                while let Some(recv) = tokio::select! {
                    biased;
                    recv = ws.next() => recv,
                    () = guard_disconnect.notified() => Some(Err(tokio_tungstenite::tungstenite::Error::ConnectionClosed)),
                    () = guard_abort.wait() => Some(Err(tokio_tungstenite::tungstenite::Error::ConnectionClosed)),
                } {
                    match recv {
                        Ok(Message::Ping(_) | Message::Pong(_)) => {}
                        Ok(message @ Message::Close(_)) => {
                            closed.store(true, atomic::Ordering::Release);
                            cbg.run(move |py, cb| {
                                _ = cb.call1(py, (super::conversion::ws_message_into_py(py, message).unwrap(),));
                            });
                            return;
                        }
                        Ok(message) => {
                            cbg.run(move |py, cb| {
                                _ = cb.call1(py, (super::conversion::ws_message_into_py(py, message).unwrap(),));
                            });
                            return;
                        }
                        _ => {
                            // treat any recv error as a disconnection
                            closed.store(true, atomic::Ordering::Release);
                            break;
                        }
                    }
                }
            }

            cbg.run(move |py, cb| {
                _ = cb.call1(
                    py,
                    (super::conversion::ws_message_into_py(py, Message::Close(None)).unwrap(),),
                );
            });
        });
        Ok(Some(PyAbortHandle::new(task.abort_handle())))
    }

    fn send<'p>(&self, py: Python<'p>, data: &Bound<'p, PyDict>) -> PyResult<Bound<'p, PyAny>> {
        match adapt_message_type(py, data) {
            Ok(ASGIMessageType::WSAccept(subproto)) => self.accept(py, subproto),
            Ok(ASGIMessageType::WSClose(frame)) => self.close(py, frame),
            Ok(ASGIMessageType::WSMessage(message)) => self.send_message(py, message),
            Ok(ASGIMessageType::HTTPResponseStart(intent)) => self.start_response(py, intent),
            Ok(ASGIMessageType::HTTPResponseBody((body, more))) => self.send_response(py, body, more),
            _ => crate::py::asyncio::err_future_into_asyncio(py, error_message!()),
        }
    }

    fn _send_cb(&self, py: Python, data: &Bound<PyDict>, cb: Py<PyAny>) -> PyResult<Option<PyAbortHandle>> {
        match adapt_message_type(py, data) {
            Ok(ASGIMessageType::WSAccept(subproto)) => self.accept_cb(subproto, cb),
            Ok(ASGIMessageType::WSClose(frame)) => Ok(Some(self.close_cb(frame, cb))),
            Ok(ASGIMessageType::WSMessage(message)) => Ok(self.send_message_cb(message, cb)),
            Ok(ASGIMessageType::HTTPResponseStart(intent)) => self.start_response_cb(intent).map(|()| None),
            Ok(ASGIMessageType::HTTPResponseBody((body, more))) => self.send_response_cb(body, more, cb),
            _ => error_message!(),
        }
    }

    fn _close(&self) {
        if let (Some(tx), res) = self.tx() {
            _ = tx.send(res);
        }
    }
}

#[inline(never)]
fn adapt_message_type(py: Python, message: &Bound<PyDict>) -> Result<ASGIMessageType, UnsupportedASGIMessage> {
    match message.get_item(pyo3::intern!(py, "type")) {
        Ok(Some(item)) => {
            let message_type: &str = item.extract()?;
            match message_type {
                "http.response.start" | "websocket.http.response.start" => Ok(ASGIMessageType::HTTPResponseStart((
                    adapt_status_code(py, message)?,
                    adapt_headers(py, message).map_err(|_| UnsupportedASGIMessage)?,
                ))),
                "http.response.body" | "websocket.http.response.body" => {
                    Ok(ASGIMessageType::HTTPResponseBody(adapt_body(py, message)))
                }
                "http.response.pathsend" => Ok(ASGIMessageType::HTTPResponseFile(adapt_file(py, message)?)),
                "websocket.accept" => {
                    let subproto: Option<String> = match message.get_item(pyo3::intern!(py, "subprotocol")) {
                        Ok(Some(item)) => item.extract::<String>().ok(),
                        _ => None,
                    };
                    Ok(ASGIMessageType::WSAccept(subproto))
                }
                "websocket.close" => {
                    let code: wsframe::coding::CloseCode = match message.get_item(pyo3::intern!(py, "code")) {
                        Ok(Some(item)) => item
                            .extract::<u16>()
                            .map_or(wsframe::coding::CloseCode::Normal, std::convert::Into::into),
                        _ => wsframe::coding::CloseCode::Normal,
                    };
                    let reason: String = match message.get_item(pyo3::intern!(py, "reason")) {
                        Ok(Some(item)) => item.extract::<String>().unwrap_or(String::new()),
                        _ => String::new(),
                    };
                    Ok(ASGIMessageType::WSClose(Some(wsframe::CloseFrame {
                        code,
                        reason: reason.into(),
                    })))
                }
                "websocket.send" => Ok(ASGIMessageType::WSMessage(ws_message_into_rs(py, message)?)),
                _ => error_message!(),
            }
        }
        _ => error_message!(),
    }
}

#[inline(always)]
fn adapt_status_code(py: Python, message: &Bound<PyDict>) -> Result<u16, UnsupportedASGIMessage> {
    match message.get_item(pyo3::intern!(py, "status"))? {
        Some(item) => Ok(item.extract()?),
        _ => error_message!(),
    }
}

#[inline(always)]
fn adapt_headers(py: Python, message: &Bound<PyDict>) -> Result<HeaderMap> {
    let mut ret = HeaderMap::new();
    for headers_item in message
        .get_item(pyo3::intern!(py, "headers"))?
        .ok_or(UnsupportedASGIMessage)?
        .try_iter()?
        .flatten()
    {
        if let Ok(htup) = headers_item.cast::<PyTuple>()
            && let Ok((key, value)) = htup.extract::<(&[u8], &[u8])>()
        {
            ret.append(HeaderName::from_bytes(key)?, HeaderValue::from_bytes(value)?);
            continue;
        }

        let htup = headers_item.extract::<Vec<PyBackedBytes>>()?;
        if htup.len() != 2 {
            return error_message!();
        }
        ret.append(HeaderName::from_bytes(&htup[0])?, HeaderValue::from_bytes(&htup[1])?);
    }
    ret.entry(HK_SERVER).or_insert(HV_SERVER);
    Ok(ret)
}

#[inline(always)]
fn adapt_body(py: Python, message: &Bound<PyDict>) -> (Box<[u8]>, bool) {
    let body = message.get_item(pyo3::intern!(py, "body"));
    let body = match body {
        Ok(Some(ref item)) => item.extract().unwrap_or(EMPTY_BYTES),
        _ => EMPTY_BYTES,
    };
    let more = match message.get_item(pyo3::intern!(py, "more_body")) {
        Ok(Some(item)) => item.extract().unwrap_or(false),
        _ => false,
    };
    (body.into(), more)
}

#[inline(always)]
fn adapt_file(py: Python, message: &Bound<PyDict>) -> PyResult<String> {
    match message.get_item(pyo3::intern!(py, "path"))? {
        Some(item) => item.extract(),
        _ => error_message!(),
    }
}

#[inline(always)]
fn ws_message_into_rs(py: Python, message: &Bound<PyDict>) -> PyResult<Message> {
    match (
        message.get_item(pyo3::intern!(py, "bytes"))?,
        message.get_item(pyo3::intern!(py, "text"))?,
    ) {
        (Some(item), None) => {
            let data: Box<[u8]> = item.extract::<Cow<[u8]>>().unwrap_or(EMPTY_BYTES).into();
            Ok(Message::Binary(body::Bytes::from(data)))
        }
        (None, Some(item)) => Ok(Message::Text(item.extract::<String>().unwrap_or(EMPTY_STRING).into())),
        (Some(itemb), Some(itemt)) => match (itemb.is_none(), itemt.is_none()) {
            (false, true) => {
                let data: Box<[u8]> = itemb.extract::<Cow<[u8]>>()?.into();
                Ok(Message::Binary(body::Bytes::from(data)))
            }
            (true, false) => Ok(itemt.extract::<String>()?.into()),
            _ => error_message!(),
        },
        _ => error_message!(),
    }
}
