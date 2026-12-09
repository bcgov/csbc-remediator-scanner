use super::*;

/// Load the catalog file, or refuse. Nothing is partly loaded.
pub fn load_catalog(path: &str) -> R<Catalog> {
    let data = read_file(path)?;
    let not_json = || catalog_err("the catalog is not valid JSON");
    let raw = J::parse(std::str::from_utf8(&data).map_err(|_| not_json())?).map_err(|_| not_json())?;
    if raw.has_dup_keys() {
        return Err(catalog_err("duplicate key in the catalog file"));
    }
    object(&raw, "catalog", &TOP_KEYS, None)?;
    if raw.get("schema_version").and_then(J::as_int) != Some(1) {
        return Err(catalog_err("catalog: unknown schema version"));
    }
    let rules = raw.get("rules").unwrap_or(&J::Null);
    object(rules, "rules", &RULE_KEYS, None)?;
    if rules.get("model_gets_shell") != Some(&J::Bool(false)) || rules.get("free_form_args") != Some(&J::Bool(false)) {
        return Err(catalog_err("rules: the model must not get a shell or free-form arguments"));
    }
    let tools_raw = match raw.get("tools") {
        Some(J::Arr(items)) if !items.is_empty() && items.len() <= 64 => items,
        _ => return Err(catalog_err("catalog.tools: must be a non-empty list")),
    };
    let mut tools = HashMap::new();
    for (index, item) in tools_raw.iter().enumerate() {
        let tool = validate_tool(item, index)?;
        if tools.contains_key(&tool.id) {
            return Err(catalog_err(format!("{}: duplicate tool id", tool.id)));
        }
        tools.insert(tool.id.clone(), tool);
    }
    Ok(Catalog { tools })
}
