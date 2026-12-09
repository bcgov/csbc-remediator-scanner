use super::*;

/// Parse `"HTTP/1.1 200 OK"` into `(status, reason)`.
pub fn parse_status_line(line: &str) -> Result<(u16, String), String> {
    let mut parts = line.splitn(3, ' ');
    let _version = parts.next().filter(|s| !s.is_empty()).ok_or("malformed status line")?;
    let code_str = parts.next().ok_or("malformed status line: missing status code")?;
    let reason = parts.next().unwrap_or("").to_string();
    let code: u16 = code_str
        .parse()
        .map_err(|_| format!("malformed status line: bad status code {code_str:?}"))?;
    Ok((code, reason))
}

/// Parse one `"Name: value"` header line (leading/trailing whitespace on the
/// value is trimmed, matching Python's `email.message` header parsing that
/// `http.server`/`http.client` use).
pub fn parse_header_line(line: &str) -> Result<(String, String), String> {
    let idx = line.find(':').ok_or_else(|| format!("malformed header line: {line:?}"))?;
    let name = line[..idx].trim();
    if name.is_empty() {
        return Err(format!("malformed header line: empty name in {line:?}"));
    }
    let value = line[idx + 1..].trim();
    Ok((name.to_string(), value.to_string()))
}

/// Read headers off `reader` until the blank line that ends them.
pub fn read_headers<R: BufRead>(reader: &mut R) -> io::Result<Vec<(String, String)>> {
    let mut headers = Vec::new();
    loop {
        match read_line(reader)? {
            None => {
                return Err(io::Error::new(
                    io::ErrorKind::UnexpectedEof,
                    "connection closed while reading headers",
                ))
            }
            Some(line) => {
                if line.is_empty() {
                    break;
                }
                let (name, value) =
                    parse_header_line(&line).map_err(|msg| io::Error::new(io::ErrorKind::InvalidData, msg))?;
                headers.push((name, value));
            }
        }
    }
    Ok(headers)
}

/// First header matching `name`, case-insensitively (as HTTP requires).
pub fn header_lookup<'a>(headers: &'a [(String, String)], name: &str) -> Option<&'a str> {
    headers
        .iter()
        .find(|(k, _)| k.eq_ignore_ascii_case(name))
        .map(|(_, v)| v.as_str())
}

/// `Content-Length`, defaulting to 0 when absent. A present-but-invalid
/// (non-numeric or negative) value is an error — this mirrors
/// `tools/toolbox/proxy.py`'s `_forward`, which refuses (400, recorded)
/// rather than treating it as "no body".
pub fn parse_content_length(headers: &[(String, String)]) -> Result<usize, String> {
    match header_lookup(headers, "Content-Length") {
        None => Ok(0),
        Some(v) => {
            let n: i64 = v.trim().parse().map_err(|_| format!("invalid Content-Length: {v:?}"))?;
            if n < 0 {
                return Err(format!("invalid Content-Length: {v:?}"));
            }
            Ok(n as usize)
        }
    }
}
