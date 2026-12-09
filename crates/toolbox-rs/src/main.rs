//! `csbc-toolbox-gate --catalog <path>`: reads one JSON request on stdin, prints one JSON line.
//! Exit codes: 0 allow, 2 deny, 3 error in the request itself.

use std::io::Write;

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    // A big stack: the pattern matcher recurses on long strings.
    let worker = std::thread::Builder::new()
        .stack_size(256 * 1024 * 1024)
        .spawn(move || csbc_toolbox_gate::protocol::run(&args))
        .map_err(|_| ())
        .and_then(|handle| handle.join().map_err(|_| ()));
    let (code, line) = worker.unwrap_or_else(|_| (3, r#"{"verdict":"error","reason":"internal failure"}"#.to_string()));
    let _ = writeln!(std::io::stdout(), "{line}");
    std::process::exit(code);
}
