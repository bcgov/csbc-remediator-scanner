//! `csbc-recording-proxy`: a plain HTTP-only recording reverse proxy for a
//! synthetic lab target. Rust port of `tools/toolbox/proxy.py`'s
//! `RecordingProxy`. No TLS/MITM; binds loopback only by default; forwards
//! only to one pinned `(target_host, target_port)`.
//!
//! Usage:
//!   csbc-recording-proxy --target-host HOST --target-port PORT --out-dir DIR
//!       [--bind-host 127.0.0.1] [--bind-port 0] [--max-body-bytes 65536]
//!       [--max-records 1000] [--max-seconds 300]
//!
//! stdout, in order: the resolved absolute path to the records file (one
//! line), then `PORT <n>` (the actual bound port, one line), then — once
//! the proxy stops, whether by limit, SIGINT, or otherwise — `exchanges
//! recorded: <n>` as the last line before exit.
//!
//! Exit codes: 2 for a bad/missing CLI argument (usage error, the
//! conventional Unix meaning), 1 for startup or recording failures, and 0
//! on a clean shutdown. The recorded count includes only successful writes.
//! Concurrent in-scope requests reserve record capacity before forwarding;
//! requests exceeding that capacity receive an unrecorded 503 response.
//!
//! Signal handling: Ctrl-C (SIGINT) triggers the same clean-shutdown path
//! as the record/time limits. No extra crate (`ctrlc`/`signal-hook`) is
//! added for this: every Rust binary on Linux already links against libc,
//! so a minimal `extern "C"` binding straight to `signal(2)` — a handful of
//! lines — gets a real signal handler without a new dependency. The handler
//! only stores `true` into an `AtomicBool` (async-signal-safe), which the
//! accept loop's existing poll already checks alongside the record/time
//! limits.

mod cli;
mod httpio;
mod paths;
mod serve;
mod server;
mod sigint;

use std::process::ExitCode;
use std::time::Duration;

/// How often the accept loop wakes up (while non-blocking-accept is
/// `WouldBlock`) to re-check the shutdown flag and the record/time limits.
pub(crate) const ACCEPT_POLL_INTERVAL: Duration = Duration::from_millis(50);

fn main() -> ExitCode {
    match serve::run() {
        Ok(()) => ExitCode::from(0),
        Err((code, message)) => {
            eprintln!("error: {message}");
            code
        }
    }
}
