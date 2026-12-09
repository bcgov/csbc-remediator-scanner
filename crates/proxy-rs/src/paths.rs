//! Private-directory and private-file discipline for `--out-dir` and its
//! records file, mirroring `tools/toolbox/proxy.py`'s `_prepare_private_dir`
//! and `_open_private_file`: create-if-missing, force mode 0700/0600, and
//! refuse (never silently proceed) if the path is a symlink or not the
//! right kind of filesystem entry.
//!
//! Linux/WSL only (uses `std::os::unix::fs` permission bits), which matches
//! the rest of this crate.
//!
//! One intentional simplification versus the Python version: Python also
//! checks the path's owning uid against `os.getuid()`. Rust's standard
//! library has no `getuid()` without an extra crate, and this is a local,
//! single-user lab tool, so that extra check is skipped here; the mode
//! 0700/0600 plus the symlink refusal below still rule out the practical
//! multi-user risk.

use std::fs::{self, File, OpenOptions};
use std::os::unix::fs::{OpenOptionsExt, PermissionsExt};
use std::path::{Path, PathBuf};

pub const RECORDS_FILE: &str = "proxy-records.jsonl";

/// Linux's `O_NOFOLLOW` (see `bits/fcntl-linux.h`); hardcoded because this
/// crate is Linux/WSL-only and avoids pulling in the `libc` crate for one
/// constant.
#[cfg(target_os = "linux")]
const O_NOFOLLOW: i32 = 0o400_000;

/// Create `out_dir` if missing and force it to mode 0700. Refuses (returns
/// `Err`) if the path exists but is a symlink or not a directory.
pub fn prepare_out_dir(out_dir: &Path) -> Result<PathBuf, String> {
    fs::create_dir_all(out_dir).map_err(|e| format!("the proxy out_dir cannot be created: {e}"))?;
    let meta = fs::symlink_metadata(out_dir)
        .map_err(|e| format!("the proxy out_dir cannot be inspected: {e}"))?;
    if meta.file_type().is_symlink() {
        return Err("the proxy out_dir must not be a symlink".to_string());
    }
    if !meta.is_dir() {
        return Err("the proxy out_dir must be a private directory of this user".to_string());
    }
    fs::set_permissions(out_dir, fs::Permissions::from_mode(0o700))
        .map_err(|e| format!("the proxy out_dir cannot be made private: {e}"))?;
    fs::canonicalize(out_dir).map_err(|e| format!("the proxy out_dir cannot be resolved: {e}"))
}

/// Open (creating if needed) the append-only records file at mode 0600,
/// refusing a symlink via `O_NOFOLLOW` and refusing a non-regular file.
pub fn open_private_file(path: &Path) -> Result<File, String> {
    let mut options = OpenOptions::new();
    options.create(true).append(true);
    #[cfg(target_os = "linux")]
    options.custom_flags(O_NOFOLLOW);
    let file = options
        .mode(0o600)
        .open(path)
        .map_err(|e| format!("the records file cannot be opened: {e}"))?;
    let meta = file
        .metadata()
        .map_err(|e| format!("the records file cannot be inspected: {e}"))?;
    if !meta.is_file() {
        return Err("the records file must be a private regular file of this user".to_string());
    }
    file.set_permissions(fs::Permissions::from_mode(0o600))
        .map_err(|e| format!("the records file cannot be made private: {e}"))?;
    Ok(file)
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::time::{SystemTime, UNIX_EPOCH};

    fn unique_tmp_dir(label: &str) -> PathBuf {
        let nanos = SystemTime::now().duration_since(UNIX_EPOCH).unwrap().as_nanos();
        std::env::temp_dir().join(format!("proxy-rs-test-{label}-{nanos}"))
    }

    #[test]
    fn prepare_out_dir_creates_and_locks_down_mode() {
        let dir = unique_tmp_dir("outdir");
        let resolved = prepare_out_dir(&dir).unwrap();
        let meta = fs::metadata(&resolved).unwrap();
        assert_eq!(meta.permissions().mode() & 0o777, 0o700);
        fs::remove_dir_all(&dir).unwrap();
    }

    #[test]
    fn open_private_file_creates_and_locks_down_mode() {
        let dir = unique_tmp_dir("file");
        prepare_out_dir(&dir).unwrap();
        let records = dir.join(RECORDS_FILE);
        let file = open_private_file(&records).unwrap();
        let meta = file.metadata().unwrap();
        assert_eq!(meta.permissions().mode() & 0o777, 0o600);
        drop(file);
        fs::remove_dir_all(&dir).unwrap();
    }
}
