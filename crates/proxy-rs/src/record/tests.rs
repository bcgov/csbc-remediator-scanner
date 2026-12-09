use super::*;

#[test]
fn hash_and_bound_counts_and_hashes_the_kept_prefix() {
    let body = b"hello world"; // 11 bytes
    let record = hash_and_bound(body, 5);
    assert_eq!(record.bytes, 5);
    assert!(record.truncated);
    let expected = Sha256::digest(b"hello"); // independent hash of the same 5 bytes
    assert_eq!(record.sha256, hex_encode(&expected));

    let whole = hash_and_bound(body, 100);
    assert_eq!(whole.bytes, 11);
    assert!(!whole.truncated);
    assert_eq!(whole.sha256, hex_encode(&Sha256::digest(body)));
}

fn headers(pairs: &[(&str, &str)]) -> Vec<(String, String)> {
    pairs
        .iter()
        .map(|(k, v)| (k.to_string(), v.to_string()))
        .collect()
}

#[test]
fn record_exchange_refuses_connect_bad_path_bad_status_and_zero_seq() {
    let empty = headers(&[]);
    assert!(record_exchange(1, 0.0, "CONNECT", "/x", &empty, b"", 200, &empty, b"", 1024)
        .is_err());
    assert!(record_exchange(1, 0.0, "connect", "/x", &empty, b"", 200, &empty, b"", 1024)
        .is_err());
    assert!(record_exchange(1, 0.0, "GET", "http://x/y", &empty, b"", 200, &empty, b"", 1024)
        .is_err());
    assert!(record_exchange(1, 0.0, "GET", "/x", &empty, b"", 99, &empty, b"", 1024).is_err());
    assert!(record_exchange(1, 0.0, "GET", "/x", &empty, b"", 600, &empty, b"", 1024).is_err());
    assert!(record_exchange(0, 0.0, "GET", "/x", &empty, b"", 200, &empty, b"", 1024).is_err());
}

#[test]
fn record_exchange_happy_path_redacts_headers_and_never_stores_raw_bodies() {
    let request_headers = headers(&[
        ("Authorization", "Bearer super-secret-token-value"),
        ("X-Forwarded-For", "10.0.0.5"),
        ("Accept", "text/plain"),
    ]);
    let response_headers = headers(&[("Set-Cookie", "session=abc"), ("Content-Type", "text/plain")]);
    let request_body = b"request body bytes";
    let response_body = b"response body bytes";

    let exchange = record_exchange(
        7,
        1_700_000_000.5,
        "POST",
        "/widgets",
        &request_headers,
        request_body,
        201,
        &response_headers,
        response_body,
        1024,
    )
    .expect("valid exchange");

    assert_eq!(exchange.seq, 7);
    assert_eq!(exchange.method, "POST");
    assert_eq!(exchange.path, "/widgets");
    assert_eq!(exchange.status, 201);

    assert_eq!(
        exchange.request.headers.get("Authorization").unwrap(),
        crate::redact::SECRET_MARK
    );
    assert_eq!(
        exchange.request.headers.get("X-Forwarded-For").unwrap(),
        crate::redact::ADDRESS_MARK
    );
    assert_eq!(exchange.request.headers.get("Accept").unwrap(), "text/plain");
    assert_eq!(
        exchange.response.headers.get("Set-Cookie").unwrap(),
        crate::redact::SECRET_MARK
    );
    assert_eq!(
        exchange.response.headers.get("Content-Type").unwrap(),
        "text/plain"
    );

    assert_eq!(exchange.request.body.bytes, request_body.len() as u64);
    assert_eq!(exchange.request.body.sha256, hex_encode(&Sha256::digest(request_body)));
    assert!(!exchange.request.body.truncated);
    assert_eq!(exchange.response.body.bytes, response_body.len() as u64);
    assert_eq!(exchange.response.body.sha256, hex_encode(&Sha256::digest(response_body)));

    // Serialized JSON holds the hash, never the body text.
    let json = serde_json::to_string(&exchange).unwrap();
    assert!(!json.contains("request body bytes"));
    assert!(!json.contains("response body bytes"));
    assert!(!json.contains("super-secret-token-value"));
    assert!(!json.contains("10.0.0.5"));
}
