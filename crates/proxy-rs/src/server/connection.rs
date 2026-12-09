use super::*;
/// Handle exactly one request on `stream`, then let it close (no
/// keep-alive, matching `tools/toolbox/proxy.py` always setting
/// `close_connection = True`).
pub fn handle_connection(stream: TcpStream, cfg: &ProxyConfig, shared: &Shared) {
    let _ = stream.set_read_timeout(Some(CLIENT_IO_TIMEOUT));
    let _ = stream.set_write_timeout(Some(CLIENT_IO_TIMEOUT));
    let Ok(read_half) = stream.try_clone() else { return };
    let mut writer = stream;
    let mut reader = BufReader::new(read_half);

    let request_line = match httpio::read_request_line(&mut reader) {
        Ok(Some(rl)) => rl,
        Ok(None) => return, // client closed without sending anything: nothing to answer
        Err(_) => {
            send_simple(&mut writer, 400, "refused: malformed request line");
            return;
        }
    };
    let headers = match httpio::read_headers(&mut reader) {
        Ok(h) => h,
        Err(_) => {
            send_simple(&mut writer, 400, "refused: malformed headers");
            return;
        }
    };

    let method = request_line.method.to_ascii_uppercase();
    let path = request_line.target;

    // Out-of-scope targets are answered directly and never recorded (as in proxy.py).
    if httpio::is_out_of_scope(&method, &path) {
        send_simple(&mut writer, 502, "refused: out-of-scope request target");
        return;
    }
    let Some(mut slot) = shared.reserve_record() else {
        send_simple(&mut writer, 503, "refused: record capacity exhausted");
        return;
    };
    if !gate::admit(shared, cfg, &method, &path, &headers, &mut writer, &mut slot) {
        return;
    }

    let content_length = match httpio::parse_content_length(&headers) {
        Ok(n) => n,
        Err(_) => {
            refuse_and_record(shared, cfg, &method, &path, &headers, 400, "refused: invalid Content-Length", &mut writer, &mut slot);
            return;
        }
    };
    let mut body = vec![0u8; content_length];
    if content_length > 0 && reader.read_exact(&mut body).is_err() {
        send_simple(&mut writer, 400, "refused: could not read request body");
        return;
    }

    let host_header = httpio::header_lookup(&headers, "Host").unwrap_or("");
    if !httpio::host_matches(host_header, &cfg.pinned_host, cfg.target_port) {
        refuse_and_record(
            shared,
            cfg,
            &method,
            &path,
            &headers,
            502,
            "refused: target does not match the pinned host",
            &mut writer,
            &mut slot,
        );
        return;
    }

    match forward_upstream(cfg, &method, &path, &headers, &body) {
        Ok((status, response_headers, response_body)) => {
            let seq = slot.next_seq();
            write_record_line(shared, record_exchange(
                seq,
                now_ts(),
                &method,
                &path,
                &headers,
                &body,
                status,
                &response_headers,
                &response_body,
                cfg.max_body_bytes,
            ));
            send_relayed_response(&mut writer, status, &response_headers, &response_body);
        }
        Err(_) => {
            refuse_and_record(
                shared,
                cfg,
                &method,
                &path,
                &headers,
                502,
                "refused: the pinned target could not be reached",
                &mut writer,
                &mut slot,
            );
        }
    }
}
