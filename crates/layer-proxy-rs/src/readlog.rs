use crate::verdict::Verdict;
use std::fs::OpenOptions;
use std::io::Write;
use std::time::{SystemTime, UNIX_EPOCH};

fn now_unix() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|d| d.as_secs())
        .unwrap_or_default()
}

pub fn append(log_path: &str, verdict: &Verdict) -> Result<(), String> {
    let mut file = OpenOptions::new()
        .create(true)
        .append(true)
        .open(log_path)
        .map_err(|_| "read log cannot be opened".to_string())?;
    let line = format!("{}\n", verdict.to_log_json(now_unix()));
    file.write_all(line.as_bytes())
        .map_err(|_| "read log cannot be written".to_string())
}
