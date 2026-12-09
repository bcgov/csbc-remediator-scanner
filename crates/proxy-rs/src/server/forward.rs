use super::*;

/// Record a refused exchange (host mismatch, bad Content-Length, or
/// unreachable upstream) with empty bodies/response headers — exactly the
/// shape `tools/toolbox/proxy.py`'s `_refuse` records — then reply to the
/// client. Unlike the CONNECT/non-origin-form case, these ARE recorded:
/// that choice is read directly off `_refuse`'s call sites in proxy.py,
/// which all go through `record_exchange`.
pub(super) fn refuse_and_record(
    shared: &Shared,
    cfg: &ProxyConfig,
    method: &str,
    path: &str,
    request_headers: &[(String, String)],
    status: u16,
    reason: &str,
    writer: &mut TcpStream,
    slot: &mut gate::RecordSlot<'_>,
) {
    let seq = slot.next_seq();
    write_record_line(shared, record_exchange(
        seq,
        now_ts(),
        method,
        path,
        request_headers,
        b"",
        status,
        &[],
        b"",
        cfg.max_body_bytes,
    ));
    send_simple(writer, status, reason);
}

/// Open a short-lived connection to the pinned upstream, send the request,
/// and read its full response. Bodies are read by `Content-Length` only; if
/// the upstream sends none, we read to EOF (we always ask it to close).
pub(super) fn forward_upstream(
    cfg: &ProxyConfig,
    method: &str,
    path: &str,
    headers: &[(String, String)],
    body: &[u8],
) -> std::io::Result<(u16, Vec<(String, String)>, Vec<u8>)> {
    let addr = format!("{}:{}", cfg.target_host, cfg.target_port);
    let mut upstream = TcpStream::connect(&addr)?;
    upstream.set_read_timeout(Some(cfg.upstream_timeout))?;
    upstream.set_write_timeout(Some(cfg.upstream_timeout))?;

    let mut request = format!("{method} {path} HTTP/1.1\r\n");
    for (name, value) in headers {
        if is_hop_by_hop(name) {
            continue;
        }
        request.push_str(name);
        request.push_str(": ");
        request.push_str(value);
        request.push_str("\r\n");
    }
    request.push_str(&format!("Content-Length: {}\r\n", body.len()));
    request.push_str("Connection: close\r\n\r\n");
    upstream.write_all(request.as_bytes())?;
    if !body.is_empty() {
        upstream.write_all(body)?;
    }

    let mut reader = BufReader::new(upstream);
    let status_line = httpio::read_line(&mut reader)?
        .ok_or_else(|| std::io::Error::new(std::io::ErrorKind::UnexpectedEof, "upstream sent no status line"))?;
    let (status, _reason) = httpio::parse_status_line(&status_line)
        .map_err(|msg| std::io::Error::new(std::io::ErrorKind::InvalidData, msg))?;
    let response_headers = httpio::read_headers(&mut reader)?;

    let no_body = method.eq_ignore_ascii_case("HEAD") || status < 200 || status == 204 || status == 304;
    let response_body = match httpio::header_lookup(&response_headers, "Content-Length") {
        _ if no_body => Vec::new(),
        Some(len_str) => {
            let len: usize = len_str
                .trim()
                .parse()
                .map_err(|_| std::io::Error::new(std::io::ErrorKind::InvalidData, "bad upstream Content-Length"))?;
            let mut buf = vec![0u8; len];
            reader.read_exact(&mut buf)?;
            buf
        }
        None => {
            let mut buf = Vec::new();
            reader.read_to_end(&mut buf)?;
            buf
        }
    };

    Ok((status, response_headers, response_body))
}
