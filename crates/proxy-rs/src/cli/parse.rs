use super::numeric::{num, positive};
use super::*;

/// Parse `argv` (not including the program name) into `Args`, or a plain
/// error message describing the first problem found.
pub fn parse_args(argv: &[String]) -> Result<Args, String> {
    let mut args = Args::default();
    let mut have_target_host = false;
    let mut have_target_port = false;
    let mut have_out_dir = false;

    let mut i = 0;
    while i < argv.len() {
        let flag = argv[i].as_str();
        let take_value = |i: &mut usize| -> Result<String, String> {
            *i += 1;
            argv.get(*i)
                .cloned()
                .ok_or_else(|| format!("missing value for {flag}"))
        };
        match flag {
            "--target-host" => {
                args.target_host = take_value(&mut i)?;
                have_target_host = true;
            }
            "--pinned-host" => {
                let v = take_value(&mut i)?;
                if v.is_empty() {
                    return Err("--pinned-host must not be empty".to_string());
                }
                args.pinned_host = Some(v);
            }
            "--target-port" => {
                let v = take_value(&mut i)?;
                args.target_port = num("--target-port", &v, "a valid TCP port")?;
                if args.target_port == 0 {
                    return Err("--target-port must be a valid TCP port (1-65535)".to_string());
                }
                have_target_port = true;
            }
            "--out-dir" => {
                args.out_dir = PathBuf::from(take_value(&mut i)?);
                have_out_dir = true;
            }
            "--bind-host" => {
                args.bind_host = take_value(&mut i)?;
            }
            "--bind-port" => {
                let v = take_value(&mut i)?;
                args.bind_port = num("--bind-port", &v, "a valid TCP port (0-65535)")?;
            }
            "--max-body-bytes" => {
                let v = take_value(&mut i)?;
                args.max_body_bytes = num("--max-body-bytes", &v, "a non-negative integer")?;
            }
            "--max-records" => {
                args.max_records = positive("--max-records", &take_value(&mut i)?)?;
            }
            "--max-seconds" => {
                args.max_seconds = positive("--max-seconds", &take_value(&mut i)?)?;
            }
            "--max-requests" => {
                args.max_requests = Some(positive("--max-requests", &take_value(&mut i)?)?);
            }
            "--allow-methods" => {
                let v = take_value(&mut i)?;
                let methods: Vec<String> = v.split(',').map(|m| m.trim().to_ascii_uppercase()).collect();
                let known = |m: &String| READ_ONLY_METHODS.contains(&m.as_str()) || WRITE_METHODS.contains(&m.as_str());
                if methods.is_empty() || !methods.iter().all(known) {
                    return Err(format!("--allow-methods: expected a comma list of {READ_ONLY_METHODS:?} or {WRITE_METHODS:?}"));
                }
                args.allowed_methods = methods;
            }
            "--require-max-requests" => {
                args.require_max_requests = true;
            }
            other => {
                return Err(format!("unknown argument: {other}"));
            }
        }
        i += 1;
    }

    if !have_target_host || args.target_host.is_empty() {
        return Err("missing required argument: --target-host".to_string());
    }
    if !have_target_port {
        return Err("missing required argument: --target-port".to_string());
    }
    if !have_out_dir || args.out_dir.as_os_str().is_empty() {
        return Err("missing required argument: --out-dir".to_string());
    }
    if args.require_max_requests && args.max_requests.is_none() {
        return Err("--require-max-requests needs --max-requests".to_string());
    }
    Ok(args)
}
