use serde::Deserialize;
use std::collections::HashMap;
use std::path::Path;

pub const ACCEPTED_BY_MIN_LEN: usize = 1;
pub const ACCEPTED_BY_MAX_LEN: usize = 64;
pub const ACCEPTED_BY_EXTRA_CHARS: &str = " @_.-";

#[derive(Deserialize, Debug)]
pub struct Entry {
    pub path: String,
    pub sha256: String,
    pub accepted_by: String,
    #[allow(dead_code)]
    pub accepted_at: String,
}

#[derive(Deserialize, Debug)]
pub struct Manifest {
    pub layers: HashMap<String, Vec<Entry>>,
}

pub fn load(path: &Path) -> Result<Manifest, String> {
    let text = std::fs::read_to_string(path).map_err(|_| "manifest unreadable".to_string())?;
    serde_json::from_str(&text).map_err(|_| "manifest malformed".to_string())
}

impl Manifest {
    /// Prefers the entry matching `sha256`; otherwise the first entry for `path`.
    pub fn find(&self, layer: &str, path: &str, sha256: &str) -> Option<&Entry> {
        let entries = self.layers.get(layer)?;
        let mut same = entries.iter().filter(|e| e.path == path);
        let first = same.next()?;
        if first.sha256 == sha256 {
            return Some(first);
        }
        same.find(|e| e.sha256 == sha256).or(Some(first))
    }
}

pub fn valid_accepted_by(name: &str) -> bool {
    let len = name.chars().count();
    (ACCEPTED_BY_MIN_LEN..=ACCEPTED_BY_MAX_LEN).contains(&len)
        && name
            .chars()
            .all(|c| c.is_ascii_alphanumeric() || ACCEPTED_BY_EXTRA_CHARS.contains(c))
}
