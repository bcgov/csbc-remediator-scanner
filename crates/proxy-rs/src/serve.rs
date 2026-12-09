use std::io::ErrorKind;
use std::net::TcpListener;
use std::process::ExitCode;
use std::sync::atomic::Ordering;
use std::time::{Duration, Instant};
use std::thread;

use crate::server::{self, ProxyConfig, Shared};
use crate::sigint::{install_sigint_handler, SHUTDOWN_REQUESTED};
use crate::{cli, paths, ACCEPT_POLL_INTERVAL};

pub(crate) fn run() -> Result<(), (ExitCode, String)> {
    let argv: Vec<String> = std::env::args().skip(1).collect();
    let args = cli::parse_args(&argv).map_err(|e| (ExitCode::from(2), e))?;

    let out_dir = paths::prepare_out_dir(&args.out_dir).map_err(|e| (ExitCode::from(1), e))?;
    let records_path = out_dir.join(paths::RECORDS_FILE);
    let records_file = paths::open_private_file(&records_path).map_err(|e| (ExitCode::from(1), e))?;

    println!("{}", records_path.display());
    use std::io::Write as _;
    let _ = std::io::stdout().flush();

    let listener = TcpListener::bind((args.bind_host.as_str(), args.bind_port))
        .map_err(|e| (ExitCode::from(1), format!("cannot bind {}:{}: {e}", args.bind_host, args.bind_port)))?;
    let bound_port = listener
        .local_addr()
        .map_err(|e| (ExitCode::from(1), format!("cannot read bound address: {e}")))?
        .port();
    println!("PORT {bound_port}");
    let _ = std::io::stdout().flush();
    listener
        .set_nonblocking(true)
        .map_err(|e| (ExitCode::from(1), format!("cannot set listener non-blocking: {e}")))?;

    install_sigint_handler();

    let cfg = ProxyConfig {
        target_host: args.target_host.clone(),
        target_port: args.target_port,
        pinned_host: args.pinned_host.clone().unwrap_or_else(|| args.target_host.clone()),
        max_body_bytes: args.max_body_bytes,
        allowed_methods: args.allowed_methods.clone(),
        upstream_timeout: Duration::from_secs(args.max_seconds.max(1)),
    };
    let shared = std::sync::Arc::new(Shared::new(records_file, args.max_requests, args.max_records));

    let started_at = Instant::now();
    let max_elapsed = Duration::from_secs(args.max_seconds);
    let mut handles = Vec::new();

    loop {
        if SHUTDOWN_REQUESTED.load(Ordering::SeqCst) || shared.recording_failed.load(Ordering::SeqCst) {
            break;
        }
        if shared.seq.load(Ordering::SeqCst) >= args.max_records {
            break;
        }
        if started_at.elapsed() >= max_elapsed {
            break;
        }
        match listener.accept() {
            Ok((stream, _addr)) => {
                let cfg = ProxyConfig {
                    target_host: cfg.target_host.clone(),
                    target_port: cfg.target_port,
                    pinned_host: cfg.pinned_host.clone(),
                    max_body_bytes: cfg.max_body_bytes,
                    allowed_methods: cfg.allowed_methods.clone(),
                    upstream_timeout: cfg.upstream_timeout,
                };
                let shared = std::sync::Arc::clone(&shared);
                handles.push(thread::spawn(move || {
                    server::handle_connection(stream, &cfg, &shared);
                }));
                // Opportunistically drop handles for threads that already
                // finished, so a long run doesn't pile up a huge Vec.
                handles.retain(|h: &thread::JoinHandle<()>| !h.is_finished());
            }
            Err(e) if e.kind() == ErrorKind::WouldBlock => {
                thread::sleep(ACCEPT_POLL_INTERVAL);
            }
            Err(_) => {
                thread::sleep(ACCEPT_POLL_INTERVAL);
            }
        }
    }

    // Each connection thread has its own read/write timeouts (see
    // server::CLIENT_IO_TIMEOUT and ProxyConfig::upstream_timeout), so this
    // join is bounded, never an unconditional hang.
    for handle in handles {
        let _ = handle.join();
    }

    println!("exchanges recorded: {}", shared.recorded.load(Ordering::SeqCst));
    let _ = std::io::stdout().flush();
    if shared.recording_failed.load(Ordering::SeqCst) {
        return Err((ExitCode::from(1), "one or more exchanges could not be recorded".to_string()));
    }
    Ok(())
}
