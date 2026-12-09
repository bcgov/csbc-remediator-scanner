use sha2::{Digest, Sha256};
use std::fs::File;
use std::io::Read;
use std::path::Path;

pub const MAX_FILE_BYTES: u64 = 16 * 1024 * 1024;

pub fn read_capped(path: &Path) -> Result<Vec<u8>, String> {
    let file = File::open(path).map_err(|_| "file cannot be opened".to_string())?;
    let mut buf = Vec::new();
    file.take(MAX_FILE_BYTES + 1)
        .read_to_end(&mut buf)
        .map_err(|_| "file cannot be read".to_string())?;
    if buf.len() as u64 > MAX_FILE_BYTES {
        return Err("file exceeds size cap".to_string());
    }
    Ok(buf)
}

pub fn sha256_hex(bytes: &[u8]) -> String {
    Sha256::digest(bytes)
        .iter()
        .map(|b| format!("{:02x}", b))
        .collect()
}
