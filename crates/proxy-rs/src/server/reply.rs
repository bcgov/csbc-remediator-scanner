use super::*;

pub(super) fn is_hop_by_hop(name: &str) -> bool {
    let lower = name.to_ascii_lowercase();
    lower == "connection" || lower == "transfer-encoding" || lower == "content-length"
}

/// Write a plain, unrecorded response: used for requests that never reach
/// `record_exchange` at all (out-of-scope targets, unparseable requests).
pub(super) fn send_simple(writer: &mut TcpStream, status: u16, reason_body: &str) {
    let body = reason_body.as_bytes();
    let head = format!(
        "HTTP/1.1 {status} {}\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
        status_text(status),
        body.len()
    );
    let _ = writer.write_all(head.as_bytes());
    let _ = writer.write_all(body);
    let _ = writer.flush();
}

/// Relay the pinned target's actual response back to the client unmodified
/// (hop-by-hop headers stripped, a fresh correct Content-Length added); the
/// live wire path is never redacted or truncated.
pub(super) fn send_relayed_response(writer: &mut TcpStream, status: u16, headers: &[(String, String)], body: &[u8]) {
    let mut head = format!("HTTP/1.1 {status} {}\r\n", status_text(status));
    for (name, value) in headers {
        if is_hop_by_hop(name) {
            continue;
        }
        head.push_str(name);
        head.push_str(": ");
        head.push_str(value);
        head.push_str("\r\n");
    }
    // An empty body with an upstream Content-Length (HEAD, 304) keeps that value.
    let length = match httpio::header_lookup(headers, "Content-Length") {
        Some(upstream) if body.is_empty() && upstream.trim().parse::<usize>().is_ok() => upstream.trim().to_string(),
        _ => body.len().to_string(),
    };
    head.push_str(&format!("Content-Length: {length}\r\nConnection: close\r\n\r\n"));
    let _ = writer.write_all(head.as_bytes());
    let _ = writer.write_all(body);
    let _ = writer.flush();
}

pub(super) fn write_record_line(shared: &Shared, exchange: Result<csbc_recording_proxy::record::Exchange, String>) {
    let result = (|| -> Result<(), String> {
        let exchange = exchange?;
        let mut line = serde_json::to_string(&exchange).map_err(|e| e.to_string())?;
        line.push('\n');
        let mut file = shared.records_file.lock().map_err(|_| "records file lock poisoned".to_string())?;
        if shared.recording_failed.load(Ordering::SeqCst) {
            return Ok(());
        }
        if let Err(error) = file.write_all(line.as_bytes()).and_then(|_| file.flush()) {
            fail_recording(shared, &error.to_string());
            return Ok(());
        }
        shared.recorded.fetch_add(1, Ordering::SeqCst);
        Ok(())
    })();
    if let Err(error) = result {
        fail_recording(shared, &error);
    }
}

fn fail_recording(shared: &Shared, error: &str) {
    if !shared.recording_failed.swap(true, Ordering::SeqCst) {
        eprintln!("error: failed to record exchange: {error}");
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn exchange() -> Result<csbc_recording_proxy::record::Exchange, String> {
        record_exchange(1, 0.0, "GET", "/", &[], b"", 200, &[], b"", 1024)
    }

    #[test]
    fn failed_write_is_reported_without_counting_a_record() {
        let file = File::open(std::env::current_exe().unwrap()).unwrap();
        let shared = Shared::new(file, None, 1);

        write_record_line(&shared, exchange());

        assert!(shared.recording_failed.load(Ordering::SeqCst));
        assert_eq!(shared.recorded.load(Ordering::SeqCst), 0);
    }

    #[test]
    fn failed_record_construction_is_reported() {
        let file = File::open(std::env::current_exe().unwrap()).unwrap();
        let shared = Shared::new(file, None, 1);

        write_record_line(&shared, Err("invalid exchange".to_string()));

        assert!(shared.recording_failed.load(Ordering::SeqCst));
        assert_eq!(shared.recorded.load(Ordering::SeqCst), 0);
    }
}
