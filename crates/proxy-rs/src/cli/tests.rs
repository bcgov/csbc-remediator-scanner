use super::*;

fn v(items: &[&str]) -> Vec<String> {
    items.iter().map(|s| s.to_string()).collect()
}

#[test]
fn parses_required_and_defaults() {
    let args = parse_args(&v(&[
        "--target-host", "127.0.0.1",
        "--target-port", "9000",
        "--out-dir", "/tmp/somewhere",
    ]))
    .unwrap();
    assert_eq!(args.target_host, "127.0.0.1");
    assert_eq!(args.target_port, 9000);
    assert_eq!(args.out_dir, PathBuf::from("/tmp/somewhere"));
    assert_eq!(args.bind_host, "127.0.0.1");
    assert_eq!(args.bind_port, 0);
    assert_eq!(args.max_body_bytes, 65_536);
    assert_eq!(args.max_records, 1_000);
    assert_eq!(args.max_seconds, 300);
}

#[test]
fn parses_all_optional_overrides() {
    let args = parse_args(&v(&[
        "--target-host", "lab.test",
        "--target-port", "8080",
        "--out-dir", "/tmp/x",
        "--bind-host", "0.0.0.0",
        "--bind-port", "4000",
        "--max-body-bytes", "1024",
        "--max-records", "5",
        "--max-seconds", "30",
    ]))
    .unwrap();
    assert_eq!(args.bind_host, "0.0.0.0");
    assert_eq!(args.bind_port, 4000);
    assert_eq!(args.max_body_bytes, 1024);
    assert_eq!(args.max_records, 5);
    assert_eq!(args.max_seconds, 30);
}

#[test]
fn missing_target_host_is_an_error() {
    let err = parse_args(&v(&["--target-port", "80", "--out-dir", "/tmp/x"])).unwrap_err();
    assert!(err.contains("--target-host"));
}

#[test]
fn missing_target_port_is_an_error() {
    let err = parse_args(&v(&["--target-host", "h", "--out-dir", "/tmp/x"])).unwrap_err();
    assert!(err.contains("--target-port"));
}

#[test]
fn missing_out_dir_is_an_error() {
    let err = parse_args(&v(&["--target-host", "h", "--target-port", "80"])).unwrap_err();
    assert!(err.contains("--out-dir"));
}

#[test]
fn bad_target_port_is_an_error() {
    let err = parse_args(&v(&[
        "--target-host", "h",
        "--target-port", "not-a-port",
        "--out-dir", "/tmp/x",
    ]))
    .unwrap_err();
    assert!(err.contains("--target-port"));
}

#[test]
fn unknown_flag_is_an_error() {
    let err = parse_args(&v(&["--nope", "1"])).unwrap_err();
    assert!(err.contains("unknown argument"));
}

#[test]
fn allows_read_methods_by_default() {
    let args = parse_args(&v(&["--target-host", "h", "--target-port", "1", "--out-dir", "/tmp/x"])).unwrap();
    assert_eq!(args.allowed_methods, v(&["GET", "HEAD", "OPTIONS"]));
}
