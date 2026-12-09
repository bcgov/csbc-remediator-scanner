//! `garage2 verify`: argument parsing, bounded file loading, run and persist.
use crate::runner::{run, Cfg};
use crate::{result, R};
use serde_json::{json, Value};
use std::io::Read;

const MAX_INPUT: u64 = 65_536;

fn load(path: &str) -> R<Value> {
    let f = std::fs::File::open(path).map_err(|e| format!("{path}: {e}"))?;
    let mut s = String::new();
    f.take(MAX_INPUT + 1).read_to_string(&mut s).map_err(|e| format!("{path}: {e}"))?;
    if s.len() as u64 > MAX_INPUT {
        return Err(format!("{path}: too large"));
    }
    serde_json::from_str(&s).map_err(|e| format!("{path}: invalid JSON: {e}"))
}

fn host_ok(h: &str) -> bool {
    !h.is_empty() && h.len() <= 253 && h.bytes().all(|c| (0x21..=0x7e).contains(&c))
}

pub fn verify(args: &[String]) -> R<Value> {
    let mut kv = std::collections::HashMap::new();
    let mut it = args.iter();
    while let Some(k) = it.next() {
        let v = it.next().ok_or_else(|| format!("missing value for {k}"))?;
        if kv.insert(k.as_str(), v.as_str()).is_some() {
            return Err(format!("duplicate argument: {k}"));
        }
    }
    let get = |k: &str| kv.get(k).copied().ok_or_else(|| format!("{k} is required"));
    let num = |k: &str| get(k)?.parse::<i64>().map_err(|_| format!("{k}: expected an integer"));
    let known = ["--target-host", "--target-port", "--pinned-host", "--routes", "--max-requests",
        "--max-seconds", "--recipe", "--meta", "--out", "--methods"];
    if let Some(k) = kv.keys().find(|k| !known.contains(k)) {
        return Err(format!("unknown argument: {k}"));
    }
    let (host, pinned) = (get("--target-host")?, get("--pinned-host")?);
    let port = u16::try_from(num("--target-port")?).map_err(|_| "--target-port: out of range")?;
    let seconds = u64::try_from(num("--max-seconds")?).map_err(|_| "--max-seconds: invalid")?;
    let max = num("--max-requests")?;
    if !host_ok(host) || !host_ok(pinned) || max < 1 || seconds < 1 || port < 1 {
        return Err("verify: invalid host, port or limits".into());
    }
    let cfg = Cfg { host: host.into(), port, pinned: pinned.into(), max_requests: max,
        routes: get("--routes")?.split(',').map(String::from).collect(), max_seconds: seconds,
        methods: crate::methods::parse(kv.get("--methods").copied())? };
    let (recipe, meta) = (load(get("--recipe")?)?, load(get("--meta")?)?);
    let doc = result::merge(&meta, run(&cfg, &recipe)?)?;
    let path = result::write(get("--out")?, &doc)?;
    Ok(json!({"run_id": doc["run_id"], "status": doc["status"], "result_path": path}))
}
