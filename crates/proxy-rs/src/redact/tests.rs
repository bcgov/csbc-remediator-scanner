use super::*;

#[test]
fn unconditional_headers_are_always_redacted() {
    for name in ["Authorization", "authorization", "Cookie", "SET-COOKIE"] {
        assert_eq!(redact_header_value(name, "plain-ish-value"), SECRET_MARK);
    }
}

#[test]
fn looks_like_header_secret_catches_common_shapes() {
    let secret_cases = [
        ("Authorization", "Bearer abc.def.ghi"),
        ("Authorization", "Basic dXNlcjpwYXNzd29yZA=="),
        ("X-Api-Key", "sk-aaaaaaaaaaaaaaaaaaaaaaaa"),
        ("X-Amz-Key-Id", "AKIAABCDEFGHIJKLMNOP"),
        ("X-Slack-Token", "xoxb-111-222-aaaaaaaaaaaaaaaaaaaaaaaa"),
        ("X-Secret", "a-reasonably-long-value"),
        ("X-Opaque", "aGVsbG93b3JsZGhlbGxvd29ybGRoZWxsbw=="),
    ];
    for (name, value) in secret_cases {
        assert!(
            looks_like_header_secret(name, value),
            "expected secret-shaped: {name}: {value}"
        );
    }
    let benign_cases = [
        ("Content-Type", "application/json"),
        ("X-Request-Id", "abc123"),
        ("Accept", "text/html"),
    ];
    for (name, value) in benign_cases {
        assert!(
            !looks_like_header_secret(name, value),
            "expected benign: {name}: {value}"
        );
    }
}

#[test]
fn holds_address_detects_ipv4_ipv6_and_internal_names() {
    let positives = [
        "10.0.0.5",
        "request from 192.168.1.1 please",
        "::1",
        "fe80::1",
        "2001:db8::1",
        "host.internal",
        "db-1.corp",
        "box.lan",
        "thing.localhost",
    ];
    for text in positives {
        assert!(holds_address(text), "expected address in: {text}");
    }
    let negatives = [
        "example.com",
        "300.300.300.300",
        "hello world",
        "not:a:colon:thing",
        "v1.2.3",
        "",
    ];
    for text in negatives {
        assert!(!holds_address(text), "did not expect address in: {text}");
    }
}

#[test]
fn redact_header_value_marks_addresses_and_passes_through_plain_values() {
    assert_eq!(redact_header_value("X-Forwarded-For", "10.0.0.5"), ADDRESS_MARK);
    assert_eq!(redact_header_value("Host", "svc.internal"), ADDRESS_MARK);
    assert_eq!(redact_header_value("Content-Type", "text/plain"), "text/plain");
}
