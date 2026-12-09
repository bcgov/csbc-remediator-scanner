use super::*;

pub(super) fn parse_template(tool_id: &str, template: &J, deny: &[String]) -> R<Vec<String>> {
    let field = format!("{tool_id}.argv_template");
    let J::Arr(items) = template else { return Err(catalog_err(format!("{field}: must be a non-empty list of strings"))) };
    if items.is_empty() || items.len() > 64 {
        return Err(catalog_err(format!("{field}: must be a non-empty list of strings")));
    }
    let mut tokens = Vec::new();
    for item in items {
        match item.as_str() {
            Some(t) if !t.is_empty() && t.chars().count() <= 300 => {
                if t.chars().any(|c| (c as u32) < 32 || c as u32 == 127) {
                    return Err(catalog_err(format!("{field}: control characters are not allowed")));
                }
                tokens.push(t.to_string());
            }
            _ => return Err(catalog_err(format!("{field}: each token must be a short non-empty string"))),
        }
    }
    if !placeholders_in(&tokens[0]).is_empty() || !fullmatch(BINARY, &tokens[0]) {
        return Err(catalog_err(format!("{field}: the first token must be a fixed program name")));
    }
    let mut seen: Vec<String> = Vec::new();
    for token in &tokens {
        let (names, rest) = scan_placeholders(token);
        if rest.contains('{') || rest.contains('}') {
            return Err(catalog_err(format!("{field}: malformed placeholder")));
        }
        for name in &names {
            if !PLACEHOLDER_TYPES.contains(&name.as_str()) {
                return Err(catalog_err(format!("{field}: free-form or unknown placeholder")));
            }
            if seen.contains(name) {
                return Err(catalog_err(format!("{field}: a placeholder is used twice")));
            }
            seen.push(name.clone());
        }
        if !names.is_empty() && token.starts_with('-') && token != OPENAPI_TOKEN {
            return Err(catalog_err(format!("{field}: a flag cannot carry a placeholder")));
        }
        if names.is_empty() && matches_deny(token, deny, true).is_some() {
            return Err(catalog_err(format!("{field}: the template holds a deny-list flag")));
        }
    }
    Ok(tokens)
}

pub(super) fn plain_path(s: &str, pattern: &str) -> bool {
    fullmatch(pattern, s) && !s.split('/').any(|p| p == "..") && !s.contains("//") && !s.ends_with('/')
}

pub(super) fn parse_tmpfs(field: &str, raw: &J) -> R<Vec<String>> {
    let J::Arr(items) = raw else { return Err(catalog_err(format!("{field}.tmpfs: must be a short list"))) };
    if items.len() > 4 {
        return Err(catalog_err(format!("{field}.tmpfs: must be a short list")));
    }
    let mut found: Vec<String> = Vec::new();
    for item in items {
        object(item, &format!("{field}.tmpfs"), &["path", "size_mb"], None)?;
        let path = match item.get("path").and_then(J::as_str) {
            Some(p) if plain_path(p, TMPFS_PATH) => p,
            _ => return Err(catalog_err(format!("{field}.tmpfs.path: must be a plain absolute path"))),
        };
        if let Some(size) = item.get("size_mb") {
            int(size, &format!("{field}.tmpfs.size_mb"), 1, MAX_TMPFS_MB)?;
        }
        if found.iter().any(|k| k == path) {
            return Err(catalog_err(format!("{field}.tmpfs: a path is listed twice")));
        }
        found.push(path.to_string());
    }
    Ok(found)
}
