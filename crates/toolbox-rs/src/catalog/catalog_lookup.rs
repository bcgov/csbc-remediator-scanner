use super::*;

impl Catalog {
    pub fn get(&self, tool_id: Option<&str>) -> R<&Tool> {
        tool_id.and_then(|id| self.tools.get(id)).ok_or_else(|| catalog_err("unknown tool id"))
    }

    /// A tool that may run, or a refusal.
    pub fn require(&self, tool_id: Option<&str>) -> R<&Tool> {
        let tool = self.get(tool_id)?;
        if tool.tier != 1 {
            return Err(catalog_err(TIER_REFUSED));
        }
        if !tool.loadable {
            return Err(catalog_err("the tool is not loadable"));
        }
        if !tool.enabled_default {
            return Err(catalog_err("the tool is disabled"));
        }
        Ok(tool)
    }
}

/// Split a token like `\{([^{}]*)\}`: (names found, text left after removing them).
pub fn scan_placeholders(token: &str) -> (Vec<String>, String) {
    let c: Vec<char> = token.chars().collect();
    let (mut names, mut rest) = (Vec::new(), String::new());
    let mut i = 0;
    while i < c.len() {
        if c[i] == '{' {
            if let Some(off) = c[i + 1..].iter().position(|x| *x == '{' || *x == '}') {
                if c[i + 1 + off] == '}' {
                    names.push(c[i + 1..i + 1 + off].iter().collect());
                    i += off + 2;
                    continue;
                }
            }
        }
        rest.push(c[i]);
        i += 1;
    }
    (names, rest)
}

pub fn placeholders_in(token: &str) -> Vec<String> {
    scan_placeholders(token).0
}

pub fn placeholders_of(template: &[String]) -> Vec<String> {
    template.iter().flat_map(|t| placeholders_in(t)).collect()
}

pub(super) fn object<'a>(v: &'a J, field: &str, keys: &[&str], required: Option<&[&str]>) -> R<&'a Vec<(String, J)>> {
    let J::Obj(pairs) = v else { return Err(catalog_err(format!("{field}: must be an object"))) };
    let have: Vec<&str> = pairs.iter().map(|(k, _)| k.as_str()).collect();
    if have.iter().any(|k| !keys.contains(k)) {
        return Err(catalog_err(format!("{field}: unknown field")));
    }
    let mut missing: Vec<&str> = required.unwrap_or(keys).iter().filter(|k| !have.contains(k)).copied().collect();
    missing.sort_unstable();
    if let Some(first) = missing.first() {
        return Err(catalog_err(format!("{field}: missing field {first}")));
    }
    Ok(pairs)
}

pub(super) fn int(v: &J, field: &str, min: i128, max: i128) -> R<i128> {
    match v.as_int() {
        Some(n) if (min..=max).contains(&n) => Ok(n),
        _ => Err(catalog_err(format!("{field}: must be an integer from {min} to {max}"))),
    }
}

pub(super) fn read_file(path: &str) -> R<Vec<u8>> {
    let info = std::fs::symlink_metadata(path).map_err(|_| catalog_err("the catalog cannot be read"))?;
    if !info.is_file() {
        return Err(catalog_err("the catalog is not a regular file"));
    }
    let mut data = Vec::new();
    std::fs::File::open(path)
        .and_then(|f| f.take(MAX_CATALOG_BYTES + 1).read_to_end(&mut data))
        .map_err(|_| catalog_err("the catalog cannot be read"))?;
    if data.len() as u64 > MAX_CATALOG_BYTES {
        return Err(catalog_err("the catalog is too large"));
    }
    Ok(data)
}
