use super::*;

/// Final gate: shape, fixed tokens, no option-looking values, deny list.
pub fn check_final_argv(tool: &Tool, argv: &[String]) -> R<()> {
    let template = &tool.template;
    if argv.len() != template.len() {
        return Err(argv_err("argv: no extra argument is accepted"));
    }
    if argv[0] != template[0] {
        return Err(argv_err("argv: the program is fixed by the template"));
    }
    for (token, fixed) in argv.iter().zip(template) {
        if token.is_empty() || token.contains(['\0', '\n', '\r']) {
            return Err(argv_err("argv: invalid token"));
        }
        if fixed == token {
            continue;
        }
        if !fixed.contains('{') {
            return Err(argv_err("argv: a fixed token was changed"));
        }
        if token.starts_with('-') && !openapi_ok(token, fixed) {
            return Err(argv_err("argv: a value looks like an option"));
        }
    }
    if let Some((_, entry)) = first_denied(argv, &tool.deny_list, &tool.literals()) {
        return Err(argv_err(format!("argv: holds a deny-list flag ({entry})")));
    }
    Ok(())
}

/// The OPENAPI_TOKEN filled with one plain value: no space, no leading dash in the value.
fn openapi_ok(token: &str, fixed: &str) -> bool {
    let head = OPENAPI_TOKEN.split('{').next().unwrap_or_default();
    let Some(rest) = token.strip_prefix(head) else { return false };
    fixed == OPENAPI_TOKEN && !rest.is_empty() && !rest.starts_with('-')
        && rest.chars().all(|c| (33..=126).contains(&(c as u32)) && !SHELL_META.contains(c))
}
