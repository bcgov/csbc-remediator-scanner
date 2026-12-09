//! Result file: allowed --meta keys, validation, and a 0700/0600 write of one result.json.
use crate::grammar::{id, text_ok};
use crate::R;
use serde_json::{Map, Value};
use std::fs::{DirBuilder, OpenOptions};
use std::io::Write;
use std::os::unix::fs::{DirBuilderExt, OpenOptionsExt};
use std::path::Path;

const MAX_BYTES: usize = 65_536;
const IDS: [&str; 8] = ["run_id", "request_id", "phase", "target_ref", "recipe_ref",
    "approval_ref", "verifier_ref", "implementer_ref"];
const SHAS: [&str; 2] = ["target_sha256", "recipe_sha256"];
const TEXTS: [&str; 5] = ["schema", "subject", "executor", "started_at", "finished_at"];

fn valid(key: &str, v: &Value) -> bool {
    let s = v.as_str().unwrap_or("");
    if IDS.contains(&key) {
        id(v).is_ok()
    } else if SHAS.contains(&key) {
        s.len() == 64 && s.bytes().all(|c| c.is_ascii_digit() || (b'a'..=b'f').contains(&c))
    } else {
        v.is_string() && text_ok(s)
    }
}

/// Copy only the allowed meta keys (all strings) in front of the run body.
pub fn merge(meta: &Value, body: Value) -> R<Value> {
    let m = meta.as_object().ok_or("meta: expected an object")?;
    let mut out = Map::new();
    for key in IDS.iter().chain(SHAS.iter()).chain(TEXTS.iter()) {
        if let Some(v) = m.get(*key) {
            if !valid(key, v) {
                return Err(format!("meta: invalid value for {key}"));
            }
            out.insert((*key).to_string(), v.clone());
        }
    }
    if !out.contains_key("run_id") {
        return Err("meta: run_id is required".into());
    }
    if let Some(b) = body.as_object() {
        out.extend(b.iter().map(|(k, v)| (k.clone(), v.clone())));
    }
    Ok(Value::Object(out))
}

/// Write OUT/<run_id>/result.json exclusively; returns its path.
pub fn write(out: &str, doc: &Value) -> R<String> {
    let run_id = doc["run_id"].as_str().ok_or("result: run_id missing")?;
    let mut text = serde_json::to_string_pretty(doc).map_err(|e| format!("result: {e}"))?;
    text.push('\n');
    if text.len() > MAX_BYTES {
        return Err("result: larger than 64 KiB".into());
    }
    let root = Path::new(out);
    if let Err(e) = std::fs::symlink_metadata(root) {
        if e.kind() != std::io::ErrorKind::NotFound {
            return Err(format!("out: {e}"));
        }
        DirBuilder::new().recursive(true).mode(0o700).create(root).map_err(|e| format!("out: {e}"))?;
    }
    let meta = std::fs::symlink_metadata(root).map_err(|e| format!("out: {e}"))?;
    if !meta.is_dir() {
        return Err("out: not a directory".into());
    }
    let dir = root.join(run_id);
    DirBuilder::new().mode(0o700).create(&dir).map_err(|e| format!("out: {e}"))?;
    let path = dir.join("result.json");
    let mut f = OpenOptions::new().write(true).create_new(true).mode(0o600).open(&path)
        .map_err(|e| format!("out: {e}"))?;
    f.write_all(text.as_bytes()).and_then(|_| f.sync_all()).map_err(|e| format!("out: {e}"))?;
    Ok(path.display().to_string())
}
