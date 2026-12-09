//! Minimal HTTP/1.1 request/response-line and header parsing, std-only.
//!
//! Deliberately narrow: request and response bodies are only ever read by
//! `Content-Length` (never chunked transfer-encoding), mirroring the
//! documented limitation of `tools/toolbox/proxy.py`. Every function here is
//! a pure parse over bytes already read from a socket (or, in tests, a
//! `Cursor`), so none of it needs a real connection to exercise.

use std::io::{self, BufRead};

const MAX_LINE_BYTES: usize = 8 * 1024;

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct RequestLine {
    pub method: String,
    pub target: String,
    pub version: String,
}

/// Read one `\r\n`- or `\n`-terminated line (trailing CR/LF stripped).
/// `Ok(None)` means the stream was already at EOF (no bytes at all read):
/// a clean place to stop, not a parse error. A non-UTF-8 or over-long line
/// is reported as `InvalidData`, never a panic.
pub fn read_line<R: BufRead>(reader: &mut R) -> io::Result<Option<String>> {
    let mut buf = Vec::new();
    let n = reader.read_until(b'\n', &mut buf)?;
    if n == 0 {
        return Ok(None);
    }
    if buf.len() > MAX_LINE_BYTES {
        return Err(io::Error::new(io::ErrorKind::InvalidData, "header or request line too long"));
    }
    while matches!(buf.last(), Some(b'\n') | Some(b'\r')) {
        buf.pop();
    }
    String::from_utf8(buf)
        .map(Some)
        .map_err(|_| io::Error::new(io::ErrorKind::InvalidData, "line is not valid UTF-8"))
}

/// Parse `"METHOD target HTTP/1.1"` into its three space-separated parts.
pub fn parse_request_line(line: &str) -> Result<RequestLine, String> {
    let parts: Vec<&str> = line.split(' ').collect();
    if parts.len() != 3 {
        return Err("malformed request line: expected \"METHOD target VERSION\"".to_string());
    }
    let (method, target, version) = (parts[0], parts[1], parts[2]);
    if method.is_empty() {
        return Err("malformed request line: empty method".to_string());
    }
    if target.is_empty() {
        return Err("malformed request line: empty target".to_string());
    }
    Ok(RequestLine {
        method: method.to_string(),
        target: target.to_string(),
        version: version.to_string(),
    })
}

/// Read the request line directly off `reader`. `Ok(None)` means the client
/// closed the connection before sending anything (not an error).
pub fn read_request_line<R: BufRead>(reader: &mut R) -> io::Result<Option<RequestLine>> {
    match read_line(reader)? {
        None => Ok(None),
        Some(line) => parse_request_line(&line)
            .map(Some)
            .map_err(|msg| io::Error::new(io::ErrorKind::InvalidData, msg)),
    }
}

mod headers;
pub use headers::*;
mod host_scope;
pub use host_scope::*;

#[cfg(test)]
mod tests;
