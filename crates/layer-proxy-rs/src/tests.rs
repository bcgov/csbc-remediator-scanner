use crate::check::evaluate;
use crate::cli::Args;
use crate::filehash::sha256_hex;
use crate::verdict::Kind;
use std::path::PathBuf;
use std::sync::atomic::{AtomicU32, Ordering};

static COUNTER: AtomicU32 = AtomicU32::new(0);
const CONTENT: &[u8] = b"layer body";
const REL: &str = "a.md";

fn temp_dir() -> PathBuf {
    let n = COUNTER.fetch_add(1, Ordering::SeqCst);
    let dir = std::env::temp_dir().join(format!("csbc-lp-{}-{}", std::process::id(), n));
    std::fs::create_dir_all(&dir).unwrap();
    std::fs::write(dir.join(REL), CONTENT).unwrap();
    dir
}

fn manifest_json(sha: &str) -> String {
    format!(
        r#"{{"layers":{{"identity":[{{"path":"{}","sha256":"{}","accepted_by":"Ana Perez","accepted_at":"2026-01-01"}}]}}}}"#,
        REL, sha
    )
}

fn args(dir: &PathBuf, layer: &str, file: &str, with_manifest: Option<&str>) -> Args {
    let manifest = dir.join("m.json");
    if let Some(text) = with_manifest {
        std::fs::write(&manifest, text).unwrap();
    }
    Args {
        layer: layer.to_string(),
        file: file.to_string(),
        root: dir.to_string_lossy().to_string(),
        manifest: manifest.to_string_lossy().to_string(),
        read_log: dir.join("log.jsonl").to_string_lossy().to_string(),
    }
}

fn kind_for(layer: &str, file: &str, manifest: Option<&str>) -> Kind {
    let dir = temp_dir();
    let kind = evaluate(&args(&dir, layer, file, manifest)).kind;
    std::fs::remove_dir_all(&dir).unwrap();
    kind
}

#[test]
fn allows_accepted_file() {
    let m = manifest_json(&sha256_hex(CONTENT));
    assert_eq!(kind_for("identity", REL, Some(&m)), Kind::Ok);
}

#[test]
fn denies_hash_mismatch() {
    let m = manifest_json(&"0".repeat(64));
    assert_eq!(kind_for("identity", REL, Some(&m)), Kind::HashMismatch);
}

#[test]
fn denies_path_traversal() {
    let m = manifest_json(&sha256_hex(CONTENT));
    assert_eq!(kind_for("identity", "../a.md", Some(&m)), Kind::PathError);
}

#[test]
fn denies_unknown_layer() {
    let m = manifest_json(&sha256_hex(CONTENT));
    assert_eq!(kind_for("secrets", REL, Some(&m)), Kind::UnknownLayer);
}

#[test]
fn denies_missing_manifest() {
    assert_eq!(kind_for("identity", REL, None), Kind::ManifestError);
}
