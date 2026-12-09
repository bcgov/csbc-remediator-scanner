use std::path::{Component, Path, PathBuf};

/// Returns the canonical path of `file` under `root`, or an error text.
pub fn resolve(root: &str, file: &str) -> Result<PathBuf, String> {
    let rel = Path::new(file);
    if file.is_empty() {
        return Err("empty file path".to_string());
    }
    for comp in rel.components() {
        match comp {
            Component::Normal(_) | Component::CurDir => {}
            _ => return Err("path must be relative without '..' or prefix".to_string()),
        }
    }
    let canon_root = Path::new(root)
        .canonicalize()
        .map_err(|_| "root cannot be resolved".to_string())?;
    let canon_file = canon_root
        .join(rel)
        .canonicalize()
        .map_err(|_| "file cannot be resolved".to_string())?;
    if canon_file.starts_with(&canon_root) {
        Ok(canon_file)
    } else {
        Err("path escapes root".to_string())
    }
}
