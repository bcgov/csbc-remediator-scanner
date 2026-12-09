//! Header redaction for the recording proxy.
//!
//! Ports two pieces of `tools/toolbox/proxy.py` / `tools/toolbox/evidence.py`:
//! unconditional redaction of a few header names, and `holds_address` (IPv4 /
//! IPv6 literal detection plus a small set of "internal" host-name suffixes).
//!
//! `looks_like_header_secret` below is deliberately NOT a port of the Python
//! project's `looks_secret` (`tools/run_report.py`), which is a large,
//! heavily-hardened scanner meant for arbitrary report text. That function is
//! explicitly out of scope here. This one only has to judge HTTP header
//! values recorded by a local lab proxy, so it stays intentionally narrow.

use std::net::{Ipv4Addr, Ipv6Addr};

/// Replaces a header value that looks like a credential.
pub const SECRET_MARK: &str = "[redacted]";

/// Replaces a header value that holds an address or internal host name.
pub const ADDRESS_MARK: &str = "[address]";

/// Header names (lowercase) that are always replaced with [`SECRET_MARK`],
/// regardless of what [`looks_like_header_secret`] thinks of their value.
/// Mirrors `_UNCONDITIONAL_HEADERS` in `tools/toolbox/proxy.py`. Callers must
/// lowercase the header name before comparing against this list.
pub const UNCONDITIONAL_HEADER_NAMES: &[&str] = &["authorization", "cookie", "set-cookie"];

mod ipv4;
pub use ipv4::*;
mod ipv6;
use ipv6::*;
mod internal_names;
use internal_names::*;
mod header_secret;
pub use header_secret::*;

#[cfg(test)]
mod tests;
