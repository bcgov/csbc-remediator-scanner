//! Rust port of the Python `tools/toolbox/proxy.py` helper logic used by the
//! recording reverse proxy: header redaction and the pure, I/O-free exchange
//! record builder. The actual TCP server lives in `src/main.rs` (built
//! separately) and uses this library.

pub mod redact;
pub mod record;
