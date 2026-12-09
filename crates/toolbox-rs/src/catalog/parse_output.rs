use super::*;

pub(super) fn parse_output(field: &str, raw: &J, template: &[String], tmpfs: &[String]) -> R<()> {
    object(raw, &format!("{field}.output"), &["mount", "file"], None)?;
    let mount = match raw.get("mount").and_then(J::as_str) {
        Some(m) if plain_path(m, TMPFS_PATH) => m,
        _ => return Err(catalog_err(format!("{field}.output.mount: must be a plain absolute path"))),
    };
    let name = match raw.get("file").and_then(J::as_str) {
        Some(n) if fullmatch(OUT_FILE_NAME, n) && n != "." && n != ".." => n,
        _ => return Err(catalog_err(format!("{field}.output.file: must be a plain file name"))),
    };
    if tmpfs.iter().any(|p| p == mount) {
        return Err(catalog_err(format!("{field}.output.mount: must not be a tmpfs path")));
    }
    if template.iter().filter(|t| t.as_str() == name).count() != 1 {
        return Err(catalog_err(format!("{field}.output: the template must hold the file name exactly once")));
    }
    if template.iter().any(|t| t.contains(mount)) {
        return Err(catalog_err(format!("{field}.output: the template must not hold the mount path")));
    }
    Ok(())
}

pub(super) fn py_blank(s: &str) -> bool {
    s.chars().all(|c| c.is_whitespace() || ('\x1c'..='\x1f').contains(&c))
}
