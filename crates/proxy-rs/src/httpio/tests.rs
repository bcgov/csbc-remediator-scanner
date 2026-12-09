use super::*;
use std::io::Cursor;

#[test]
fn parses_a_normal_request_line() {
    let rl = parse_request_line("GET /foo/bar HTTP/1.1").unwrap();
    assert_eq!(rl.method, "GET");
    assert_eq!(rl.target, "/foo/bar");
    assert_eq!(rl.version, "HTTP/1.1");
}

#[test]
fn rejects_a_malformed_request_line() {
    assert!(parse_request_line("GET /foo").is_err());
    assert!(parse_request_line("").is_err());
    assert!(parse_request_line("GET  /foo HTTP/1.1 extra").is_err());
}

#[test]
fn reads_request_line_and_headers_from_a_buffer() {
    let data = b"GET /x HTTP/1.1\r\nHost: lab.test:8080\r\nX-Thing: 1\r\n\r\n";
    let mut reader = Cursor::new(&data[..]);
    let rl = read_request_line(&mut reader).unwrap().unwrap();
    assert_eq!((rl.method.as_str(), rl.target.as_str()), ("GET", "/x"));
    let headers = read_headers(&mut reader).unwrap();
    assert_eq!(header_lookup(&headers, "host"), Some("lab.test:8080"));
    assert_eq!(header_lookup(&headers, "x-thing"), Some("1"));
}

#[test]
fn read_request_line_is_none_on_immediate_eof() {
    let mut reader = Cursor::new(&b""[..]);
    assert!(read_request_line(&mut reader).unwrap().is_none());
}

#[test]
fn parses_status_line() {
    let (code, reason) = parse_status_line("HTTP/1.1 404 Not Found").unwrap();
    assert_eq!(code, 404);
    assert_eq!(reason, "Not Found");
}

#[test]
fn content_length_defaults_to_zero_when_absent() {
    let headers: Vec<(String, String)> = vec![];
    assert_eq!(parse_content_length(&headers), Ok(0));
}

#[test]
fn content_length_invalid_is_an_error() {
    let headers = vec![("Content-Length".to_string(), "not-a-number".to_string())];
    assert!(parse_content_length(&headers).is_err());
    let negative = vec![("Content-Length".to_string(), "-5".to_string())];
    assert!(parse_content_length(&negative).is_err());
}

#[test]
fn content_length_valid_is_parsed() {
    let headers = vec![("Content-Length".to_string(), "42".to_string())];
    assert_eq!(parse_content_length(&headers), Ok(42));
}

#[test]
fn connect_and_non_origin_form_targets_are_out_of_scope() {
    assert!(is_out_of_scope("CONNECT", "lab.test:443"));
    assert!(is_out_of_scope("connect", "/anything"));
    assert!(is_out_of_scope("GET", "http://lab.test/foo"));
    assert!(is_out_of_scope("GET", "*"));
    assert!(!is_out_of_scope("GET", "/foo"));
    assert!(!is_out_of_scope("POST", "/"));
}

#[test]
fn host_matches_pinned_target_with_and_without_explicit_port() {
    assert!(host_matches("lab.test:8080", "lab.test", 8080));
    assert!(host_matches("LAB.TEST:8080", "lab.test", 8080));
    assert!(host_matches("lab.test", "lab.test", 80));
    assert!(!host_matches("lab.test:9090", "lab.test", 8080));
    assert!(!host_matches("other.test:8080", "lab.test", 8080));
    assert!(!host_matches("", "lab.test", 8080));
}
