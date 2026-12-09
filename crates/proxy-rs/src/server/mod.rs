//! Per-connection handling: parse one HTTP/1.1 request, forward it to the
//! one pinned upstream target, relay the response back unmodified, and
//! record a bounded/redacted copy of the exchange. Mirrors
//! `tools/toolbox/proxy.py`'s `_make_handler`/`RecordingProxy` behavior.

use std::fs::File;
use std::io::{BufReader, Read, Write};
use std::net::TcpStream;
use std::sync::atomic::{AtomicBool, AtomicU64, AtomicUsize, Ordering};
use std::sync::Mutex;
use std::time::{Duration, SystemTime, UNIX_EPOCH};

use csbc_recording_proxy::record::record_exchange;

use crate::httpio;

/// How long a connection thread will wait on client I/O before giving up.
/// Bounds how long `main`'s join of in-flight threads can ever take.
const CLIENT_IO_TIMEOUT: Duration = Duration::from_secs(30);

pub struct ProxyConfig {
    pub target_host: String,
    pub target_port: u16,
    /// Host name the client must send; the connection still goes to `target_host`.
    pub pinned_host: String,
    pub max_body_bytes: usize,
    pub allowed_methods: Vec<String>,
    /// Socket timeout used when talking to the pinned upstream target;
    /// mirrors `tools/toolbox/proxy.py`'s use of `max_seconds` as the
    /// `http.client.HTTPConnection` timeout.
    pub upstream_timeout: Duration,
}

pub struct Shared {
    pub seq: AtomicU64,
    pub recorded: AtomicU64,
    pub recording_failed: AtomicBool,
    pub records_file: Mutex<File>,
    pub record_slots: AtomicU64,
    pub max_records: u64,
    /// Requests admitted so far (refused ones included), for `--max-requests`.
    pub admitted: AtomicUsize,
    pub max_requests: Option<usize>,
}

fn now_ts() -> f64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|d| d.as_secs_f64())
        .unwrap_or(0.0)
}

fn status_text(code: u16) -> &'static str {
    match code {
        200 => "OK",
        201 => "Created",
        204 => "No Content",
        301 => "Moved Permanently",
        302 => "Found",
        304 => "Not Modified",
        400 => "Bad Request",
        401 => "Unauthorized",
        403 => "Forbidden",
        404 => "Not Found",
        405 => "Method Not Allowed",
        429 => "Too Many Requests",
        500 => "Internal Server Error",
        502 => "Bad Gateway",
        503 => "Service Unavailable",
        _ => "Unknown",
    }
}

mod reply;
use reply::*;
mod gate;
mod forward;
use forward::*;
mod connection;
pub use connection::*;
