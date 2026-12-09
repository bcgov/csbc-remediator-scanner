use super::*;

pub(super) fn validate_tool(raw: &J, index: usize) -> R<Tool> {
    let mut field = format!("tools[{index}]");
    let required: Vec<&str> = TOOL_KEYS.iter().filter(|k| !OPTIONAL_TOOL_KEYS.contains(k)).copied().collect();
    object(raw, &field, &TOOL_KEYS, Some(&required))?;
    let get = |k: &str| raw.get(k).unwrap_or(&J::Null);
    let tool_id = match get("id").as_str() {
        Some(id) if is_name(id) => id.to_string(),
        _ => return Err(catalog_err(format!("{field}.id: invalid id"))),
    };
    field = tool_id.clone();
    let tier = match get("tier").as_int() {
        Some(1) => 1,
        _ => return Err(catalog_err(format!("{field}: {TIER_REFUSED}"))),
    };
    let mut flags = [false; 2];
    for (slot, key) in ["enabled_default", "loadable"].iter().enumerate() {
        match get(key) {
            J::Bool(b) => flags[slot] = *b,
            _ => return Err(catalog_err(format!("{field}.{key}: must be true or false"))),
        }
    }
    let (enabled_default, loadable) = (flags[0], flags[1]);

    object(get("image"), &format!("{field}.image"), &["upstream", "image_digest"], None)?;
    let (upstream, digest) = (get("image").get("upstream"), get("image").get("image_digest"));
    if let Some(d) = digest.filter(|d| **d != J::Null) {
        if !d.as_str().is_some_and(|s| fullmatch(DIGEST, s)) {
            return Err(catalog_err(format!("{field}.image.image_digest: must be null or sha256:<64 hex>")));
        }
    }
    if loadable && !upstream.and_then(J::as_str).is_some_and(|u| !py_blank(u) && u.chars().count() <= 200) {
        return Err(catalog_err(format!("{field}.image.upstream: a loadable tool needs an image name")));
    }
    if upstream.is_some_and(|u| *u != J::Null && u.as_str().is_none()) {
        return Err(catalog_err(format!("{field}.image.upstream: must be a string or null")));
    }

    let deny: Vec<String> = match get("flag_deny_list") {
        J::Arr(items) if items.len() <= 200 && items.iter().all(|d| d.as_str().is_some_and(|s| !s.is_empty())) => {
            items.iter().filter_map(J::as_str).map(str::to_string).collect()
        }
        _ => return Err(catalog_err(format!("{field}.flag_deny_list: must be a list of strings"))),
    };
    if deny.is_empty() {
        return Err(catalog_err(format!("{field}.flag_deny_list: must not be empty")));
    }

    let template = parse_template(&tool_id, get("argv_template"), &deny)?;

    let approvals: Vec<String> = match get("required_approvals") {
        J::Arr(items) if items.iter().all(|a| a.as_str().is_some_and(is_name)) => {
            items.iter().filter_map(J::as_str).map(str::to_string).collect()
        }
        _ => return Err(catalog_err(format!("{field}.required_approvals: must be a list of names"))),
    };
    if !approvals.iter().any(|a| a == "recon_connectivity_approval") {
        return Err(catalog_err(format!("{field}.required_approvals: the recon approval is required")));
    }

    let limits = parse_limits(&field, get("limits"), &template)?;
    let egress_mode = parse_network_policy(&field, get("network_policy"))?;

    let oc_tunnel = parse_oc_tunnel(&field, get("network_policy"))?;

    let validation = parse_parser(&field, raw, get("parser"))?;
    let tmpfs = parse_tmpfs(&field, raw.get("tmpfs").unwrap_or(&J::Arr(Vec::new())))?;

    match raw.get("container_user") {
        None => {}
        Some(J::Str(u)) if fullmatch(CONTAINER_USER, u) => {}
        Some(_) => return Err(catalog_err(format!("{field}.container_user: must be a numeric uid:gid, never root"))),
    }
    match raw.get("workdir") {
        None => {}
        Some(J::Str(w)) if fullmatch(TMPFS_PATH, w) && !w.split('/').any(|p| p == "..") && !w.contains("//") && !w.ends_with('/') => {}
        Some(_) => return Err(catalog_err(format!("{field}.workdir: must be a plain absolute path"))),
    }
    if let Some(out) = raw.get("output") {
        parse_output(&field, out, &template, &tmpfs)?;
    } else if template.iter().any(|t| {
        t.starts_with("/out") || t.starts_with("/zap/wrk") || t.ends_with(".json") || t.ends_with(".jsonl")
    }) {
        return Err(catalog_err(format!("{field}.argv_template: an output file token needs an output entry")));
    }

    Ok(Tool {
        id: tool_id, tier, enabled_default, loadable, template, deny_list: deny,
        required_approvals: approvals, limits, egress_mode: egress_mode.to_string(), oc_tunnel,
        parser_validation: validation.to_string(),
    })
}
