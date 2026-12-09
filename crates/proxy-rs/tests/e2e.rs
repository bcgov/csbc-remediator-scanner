//! One true end-to-end test: start a tiny loopback fixture as the fake
//! upstream, run the real `csbc-recording-proxy` binary against it, send it
//! one request through the proxy, and check both the relayed response and
//! the recorded JSONL line. Bounded throughout (`--max-seconds 2`, short
//! socket timeouts) and everything is joined/shut down before the test
//! returns.

use std::io::{BufRead, BufReader, Read, Write};
use std::net::{TcpListener, TcpStream};
use std::process::{Command, Stdio};
use std::time::Duration;

use sha2::{Digest, Sha256};

/// A fake upstream that answers exactly one request with a fixed 200 and
/// body, then stops. Runs on its own thread so the test can drive the proxy
/// concurrently; the thread is joined before the test returns.
fn spawn_fake_upstream(body: &'static [u8]) -> (u16, std::thread::JoinHandle<()>) {
    let listener = TcpListener::bind("127.0.0.1:0").expect("bind fake upstream");
    let port = listener.local_addr().unwrap().port();
    let handle = std::thread::spawn(move || {
        listener.set_nonblocking(false).ok();
        if let Ok((mut stream, _)) = listener.accept() {
            stream.set_read_timeout(Some(Duration::from_secs(5))).ok();
            // Drain and discard the request (headers + optional body); we
            // don't need to parse it to answer deterministically.
            let mut reader = BufReader::new(stream.try_clone().unwrap());
            let mut content_length = 0usize;
            loop {
                let mut line = String::new();
                if reader.read_line(&mut line).unwrap_or(0) == 0 {
                    break;
                }
                let trimmed = line.trim_end();
                if trimmed.is_empty() {
                    break;
                }
                if let Some(v) = trimmed.strip_prefix("Content-Length:").or_else(|| trimmed.strip_prefix("content-length:")) {
                    content_length = v.trim().parse().unwrap_or(0);
                }
            }
            if content_length > 0 {
                let mut buf = vec![0u8; content_length];
                let _ = reader.read_exact(&mut buf);
            }
            let head = format!(
                "HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\nContent-Length: {}\r\n\r\n",
                body.len()
            );
            let _ = stream.write_all(head.as_bytes());
            let _ = stream.write_all(body);
            let _ = stream.flush();
        }
    });
    (port, handle)
}

fn unique_out_dir() -> std::path::PathBuf {
    let nanos = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .unwrap()
        .as_nanos();
    std::env::temp_dir().join(format!("proxy-rs-e2e-{nanos}"))
}

#[test]
fn forwards_one_request_and_records_it() {
    const RESPONSE_BODY: &[u8] = b"hello from the lab target";
    let (upstream_port, upstream_handle) = spawn_fake_upstream(RESPONSE_BODY);

    let out_dir = unique_out_dir();
    let bin = env!("CARGO_BIN_EXE_csbc-recording-proxy");
    let mut child = Command::new(bin)
        .args([
            "--target-host",
            "127.0.0.1",
            "--target-port",
            &upstream_port.to_string(),
            "--out-dir",
            out_dir.to_str().unwrap(),
            "--bind-port",
            "0",
            "--max-seconds",
            "2",
        ])
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .expect("spawn csbc-recording-proxy");

    let mut child_out = BufReader::new(child.stdout.take().expect("child stdout"));
    let mut records_path_line = String::new();
    child_out.read_line(&mut records_path_line).expect("read records path line");
    let records_path = records_path_line.trim().to_string();
    assert!(!records_path.is_empty(), "expected a records path on the first stdout line");

    let mut port_line = String::new();
    child_out.read_line(&mut port_line).expect("read PORT line");
    let port_line = port_line.trim();
    let port: u16 = port_line
        .strip_prefix("PORT ")
        .expect("expected a line of the form 'PORT <n>'")
        .parse()
        .expect("port should be numeric");

    // Send one well-formed, in-scope request through the proxy.
    let mut client = TcpStream::connect(("127.0.0.1", port)).expect("connect to proxy");
    client.set_read_timeout(Some(Duration::from_secs(5))).unwrap();
    let request = format!("GET /hello HTTP/1.1\r\nHost: 127.0.0.1:{upstream_port}\r\nConnection: close\r\n\r\n");
    client.write_all(request.as_bytes()).unwrap();

    let mut response = Vec::new();
    client.read_to_end(&mut response).unwrap();
    let response_text = String::from_utf8_lossy(&response);
    assert!(response_text.starts_with("HTTP/1.1 200"), "unexpected status line: {response_text}");
    assert!(
        response_text.ends_with(std::str::from_utf8(RESPONSE_BODY).unwrap()),
        "relayed body did not match the upstream's body: {response_text}"
    );

    // The proxy self-stops after --max-seconds; wait for it (bounded).
    let status = child.wait().expect("wait for proxy to exit");
    assert!(status.success(), "proxy exited with {status:?}");

    let mut remaining_stdout = String::new();
    child_out.read_to_string(&mut remaining_stdout).unwrap();
    assert!(
        remaining_stdout.trim() == "exchanges recorded: 1",
        "expected a final 'exchanges recorded: N' line, got {remaining_stdout:?}"
    );

    upstream_handle.join().expect("join fake upstream thread");

    // Check the recorded JSONL line.
    let records_contents = std::fs::read_to_string(&records_path).expect("read records file");
    let lines: Vec<&str> = records_contents.lines().collect();
    assert_eq!(lines.len(), 1, "expected exactly one recorded exchange, got {lines:?}");
    let record: serde_json::Value = serde_json::from_str(lines[0]).expect("parse recorded JSON line");

    assert_eq!(record["seq"], 1);
    assert_eq!(record["method"], "GET");
    assert_eq!(record["path"], "/hello");
    assert_eq!(record["status"], 200);
    assert_eq!(record["request"]["body"]["bytes"], 0);
    assert_eq!(record["response"]["body"]["bytes"], RESPONSE_BODY.len() as u64);
    assert_eq!(record["response"]["body"]["truncated"], false);
    let expected_digest = format!("{:x}", Sha256::digest(RESPONSE_BODY));
    assert_eq!(record["response"]["body"]["sha256"], expected_digest);

    let _ = std::fs::remove_dir_all(&out_dir);
}

#[cfg(target_os = "linux")]
#[test]
fn recording_failure_exits_unsuccessfully_without_counting_the_exchange() {
    let out_dir = unique_out_dir();
    let bin = env!("CARGO_BIN_EXE_csbc-recording-proxy");
    let mut child = Command::new("sh")
        .args([
            "-c",
            "trap '' XFSZ; ulimit -f 0; exec \"$@\"",
            "proxy-test",
            bin,
            "--target-host",
            "127.0.0.1",
            "--target-port",
            "9",
            "--out-dir",
            out_dir.to_str().unwrap(),
            "--bind-port",
            "0",
            "--max-seconds",
            "5",
        ])
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .expect("spawn proxy with a zero file-size limit");
    let mut child_out = BufReader::new(child.stdout.take().unwrap());
    let mut line = String::new();
    child_out.read_line(&mut line).unwrap();
    assert!(!line.trim().is_empty(), "expected a records path");
    line.clear();
    child_out.read_line(&mut line).unwrap();
    let port: u16 = line.trim().strip_prefix("PORT ").unwrap().parse().unwrap();

    let mut client = TcpStream::connect(("127.0.0.1", port)).unwrap();
    client.set_read_timeout(Some(Duration::from_secs(5))).unwrap();
    client.write_all(b"GET / HTTP/1.1\r\nHost: other.example\r\n\r\n").unwrap();
    let mut response = Vec::new();
    client.read_to_end(&mut response).unwrap();
    assert!(response.starts_with(b"HTTP/1.1 502"));

    let output = child.wait_with_output().unwrap();
    let mut remaining_stdout = String::new();
    child_out.read_to_string(&mut remaining_stdout).unwrap();
    assert!(!output.status.success());
    assert_eq!(remaining_stdout.trim(), "exchanges recorded: 0");
    assert!(String::from_utf8_lossy(&output.stderr).contains("failed to record exchange"));
    let _ = std::fs::remove_dir_all(&out_dir);
}

#[test]
fn record_limit_is_respected_with_concurrent_requests() {
    let upstream = TcpListener::bind("127.0.0.1:0").unwrap();
    let upstream_port = upstream.local_addr().unwrap().port();
    let (accepted_tx, accepted_rx) = std::sync::mpsc::channel();
    let (release_tx, release_rx) = std::sync::mpsc::channel();
    let upstream_handle = std::thread::spawn(move || {
        let (mut stream, _) = upstream.accept().unwrap();
        accepted_tx.send(()).unwrap();
        release_rx.recv_timeout(Duration::from_secs(5)).unwrap();
        stream.write_all(b"HTTP/1.1 200 OK\r\nContent-Length: 0\r\n\r\n").unwrap();
    });

    let out_dir = unique_out_dir();
    let mut child = Command::new(env!("CARGO_BIN_EXE_csbc-recording-proxy"))
        .args([
            "--target-host", "127.0.0.1",
            "--target-port", &upstream_port.to_string(),
            "--out-dir", out_dir.to_str().unwrap(),
            "--bind-port", "0",
            "--max-records", "1",
            "--max-seconds", "3",
        ])
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn().unwrap();
    let mut child_out = BufReader::new(child.stdout.take().unwrap());
    let mut line = String::new();
    child_out.read_line(&mut line).unwrap();
    let records_path = line.trim().to_string();
    line.clear();
    child_out.read_line(&mut line).unwrap();
    let port: u16 = line.trim().strip_prefix("PORT ").unwrap().parse().unwrap();
    let request = format!("GET / HTTP/1.1\r\nHost: 127.0.0.1:{upstream_port}\r\n\r\n");

    let mut first = TcpStream::connect(("127.0.0.1", port)).unwrap();
    first.set_read_timeout(Some(Duration::from_secs(5))).unwrap();
    first.write_all(request.as_bytes()).unwrap();
    accepted_rx.recv_timeout(Duration::from_secs(5)).unwrap();

    let mut second = TcpStream::connect(("127.0.0.1", port)).unwrap();
    second.set_read_timeout(Some(Duration::from_secs(1))).unwrap();
    second.write_all(request.as_bytes()).unwrap();
    let mut second_response = Vec::new();
    let second_read = second.read_to_end(&mut second_response);
    release_tx.send(()).unwrap();
    let mut first_response = Vec::new();
    first.read_to_end(&mut first_response).unwrap();
    let output = child.wait_with_output().unwrap();
    upstream_handle.join().unwrap();

    let records = std::fs::read_to_string(records_path).unwrap();
    let _ = std::fs::remove_dir_all(&out_dir);
    assert!(output.status.success());
    assert!(first_response.starts_with(b"HTTP/1.1 200"));
    assert!(second_read.is_ok() && second_response.starts_with(b"HTTP/1.1 503"));
    assert_eq!(records.lines().count(), 1);
}
