use super::*;

/// Builds one [`Exchange`], or refuses it. Mirrors `record_exchange`'s
/// validation in `tools/toolbox/proxy.py`:
///
/// - refuses a `CONNECT`-style target (case-insensitive);
/// - refuses a `path` that is not a plain origin-form path starting with `/`;
/// - refuses a `status` outside `100..=599`;
/// - refuses `seq == 0` (the Rust `u64` type already rules out a negative
///   `seq`, so this is the only way to violate the Python "must be a
///   positive int" rule).
///
/// Every header value is redacted with [`redact_header_value`] before being
/// stored. Both bodies are bounded and hashed with [`hash_and_bound`]; the
/// raw bytes are never put in the returned [`Exchange`].
pub fn record_exchange(
    seq: u64,
    now_ts: f64,
    method: &str,
    path: &str,
    request_headers: &[(String, String)],
    request_body: &[u8],
    status: u16,
    response_headers: &[(String, String)],
    response_body: &[u8],
    max_body_bytes: usize,
) -> Result<Exchange, String> {
    if method.eq_ignore_ascii_case("CONNECT") {
        return Err("refused: a CONNECT-style target is out of scope".to_string());
    }
    if !path.starts_with('/') {
        return Err(
            "refused: path must be a plain origin-form path starting with '/'".to_string(),
        );
    }
    if !(100..=599).contains(&status) {
        return Err("refused: status must be an HTTP status code in 100..=599".to_string());
    }
    if seq == 0 {
        return Err("refused: seq must be a positive int".to_string());
    }
    Ok(Exchange {
        seq,
        ts: now_ts,
        method: method.to_string(),
        path: path.to_string(),
        status,
        request: Direction {
            headers: redact_headers(request_headers),
            body: hash_and_bound(request_body, max_body_bytes),
        },
        response: Direction {
            headers: redact_headers(response_headers),
            body: hash_and_bound(response_body, max_body_bytes),
        },
    })
}
