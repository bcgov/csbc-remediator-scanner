//! Pure, I/O-free exchange record building. Ports `_body_meta` and
//! `record_exchange` from `tools/toolbox/proxy.py`.
//!
//! A record never holds a raw request or response body: only the kept byte
//! count, its SHA-256 digest, and a truncation flag are kept, in
//! [`BodyRecord`]. The caller (the sibling TCP server) is responsible for
//! bounding how many raw bytes it reads off the wire before calling in here;
//! this module only ever hashes and counts what it is given.

use sha2::{Digest, Sha256};
use std::collections::BTreeMap;

use crate::redact::redact_header_value;

/// Byte count, SHA-256 digest and truncation flag for a captured body.
/// Deliberately has no field for the raw bytes themselves.
#[derive(serde::Serialize)]
pub struct BodyRecord {
    pub bytes: u64,
    pub sha256: String,
    pub truncated: bool,
}

/// Computes [`BodyRecord`] for `body`, hashing only the first
/// `max_body_bytes` of it. `truncated` is true if `body` held more than
/// that. Mirrors `_body_meta`.
pub fn hash_and_bound(body: &[u8], max_body_bytes: usize) -> BodyRecord {
    let kept_len = body.len().min(max_body_bytes);
    let kept = &body[..kept_len];
    let digest = Sha256::digest(kept);
    BodyRecord {
        bytes: kept_len as u64,
        sha256: hex_encode(&digest),
        truncated: body.len() > max_body_bytes,
    }
}

fn hex_encode(bytes: &[u8]) -> String {
    const HEX: &[u8; 16] = b"0123456789abcdef";
    let mut out = String::with_capacity(bytes.len() * 2);
    for b in bytes {
        out.push(HEX[(b >> 4) as usize] as char);
        out.push(HEX[(b & 0x0f) as usize] as char);
    }
    out
}

/// One request or response side of an [`Exchange`]: its (redacted) headers
/// and bounded body metadata. `headers` is a `BTreeMap` so the JSON object
/// keys serialize in a fixed, deterministic (sorted) order, the same way
/// `tools/toolbox/proxy.py`'s `_append` dumps records with `sort_keys=True`.
#[derive(serde::Serialize)]
pub struct Direction {
    pub headers: BTreeMap<String, String>,
    pub body: BodyRecord,
}

/// One recorded proxy exchange: a request and its response.
#[derive(serde::Serialize)]
pub struct Exchange {
    pub seq: u64,
    pub ts: f64,
    pub method: String,
    pub path: String,
    pub status: u16,
    pub request: Direction,
    pub response: Direction,
}

fn redact_headers(headers: &[(String, String)]) -> BTreeMap<String, String> {
    headers
        .iter()
        .map(|(name, value)| (name.clone(), redact_header_value(name, value)))
        .collect()
}

mod build;
pub use build::*;

#[cfg(test)]
mod tests;
