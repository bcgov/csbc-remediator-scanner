//! Command-line argument parsing for the recording proxy binary.
//!
//! Only the `--flag value` form is supported (no `--flag=value`), which keeps
//! the parser a handful of lines. Pure function, no I/O, so it is unit
//! tested directly without a process or a socket.

use std::path::PathBuf;

/// Methods that never change target state; the default when `--allow-methods` is absent.
pub const READ_ONLY_METHODS: [&str; 3] = ["GET", "HEAD", "OPTIONS"];
/// Methods that change target state; allowed only when `--allow-methods` names them.
pub const WRITE_METHODS: [&str; 4] = ["POST", "PUT", "DELETE", "PATCH"];
/// The methods the proxy accepts when `--allow-methods` is absent: read-only, never all six.
/// Python passes the approved list explicitly.
pub const DEFAULT_METHODS: [&str; 3] = READ_ONLY_METHODS;

#[derive(Debug, Clone)]
pub struct Args {
    pub target_host: String,
    pub target_port: u16,
    /// Name the client's `Host` header must carry. Defaults to `target_host`.
    pub pinned_host: Option<String>,
    pub out_dir: PathBuf,
    pub bind_host: String,
    pub bind_port: u16,
    pub max_body_bytes: usize,
    pub max_records: u64,
    pub max_seconds: u64,
    /// Hard cap on admitted requests (refused ones included); `None` = unlimited.
    pub max_requests: Option<usize>,
    /// Refuse to start without `--max-requests` (set only by the Garage 2.0 path).
    pub require_max_requests: bool,
    /// Method allowlist enforced by the gate; read-only unless `--allow-methods` names more.
    pub allowed_methods: Vec<String>,
}

impl Default for Args {
    fn default() -> Self {
        Args {
            target_host: String::new(),
            target_port: 0,
            pinned_host: None,
            out_dir: PathBuf::new(),
            bind_host: "127.0.0.1".to_string(),
            bind_port: 0,
            max_body_bytes: 65_536,
            max_records: 1_000,
            max_seconds: 300,
            max_requests: None,
            require_max_requests: false,
            allowed_methods: DEFAULT_METHODS.iter().map(|m| m.to_string()).collect(),
        }
    }
}

mod numeric;
mod parse;
pub use parse::*;

#[cfg(test)]
mod tests;
