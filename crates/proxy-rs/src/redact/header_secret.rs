use super::*;

pub(super) const AUTH_SCHEMES: &[&str] = &["bearer ", "basic ", "digest "];

pub(super) const VENDOR_PREFIXES: &[&str] = &["token ", "sk-", "gh_", "ghp_", "akia", "xox"];

pub(super) const KEY_NAME_HINTS: &[&str] = &["token", "secret", "key", "auth"];

/// A deliberately NARROW, HTTP-header-value-only secret heuristic. This is
/// NOT the Python project's general-purpose `looks_secret`
/// (`tools/run_report.py`), which scans arbitrary report text and is
/// explicitly out of scope for this crate. It only catches the common,
/// easily-recognized shapes a captured header value takes:
///
/// - a `Bearer `/`Basic `/`Digest ` auth scheme prefix;
/// - a handful of well-known vendor token prefixes (`sk-`, `gh_`, `ghp_`,
///   `AKIA`, `xox...` for Slack, a bare `token ` prefix);
/// - a header name that itself names a credential (`token`, `secret`,
///   `key`, `auth`) paired with a non-trivial (8+ char) value;
/// - a long (24+ char) contiguous run of base64-like or hex-like characters,
///   which is how most opaque API keys and tokens are shaped.
///
/// False positives (over-redaction) are safe for this proxy's purpose; false
/// negatives are the risk this function is narrowing, not eliminating.
pub fn looks_like_header_secret(name: &str, value: &str) -> bool {
    let trimmed = value.trim();
    if trimmed.is_empty() {
        return false;
    }
    let lower = trimmed.to_ascii_lowercase();
    if AUTH_SCHEMES.iter().any(|p| lower.starts_with(p)) {
        return true;
    }
    if VENDOR_PREFIXES.iter().any(|p| lower.starts_with(p)) {
        return true;
    }
    let lname = name.to_ascii_lowercase();
    if trimmed.len() >= 8 && KEY_NAME_HINTS.iter().any(|h| lname.contains(h)) {
        return true;
    }
    has_long_token_run(trimmed)
}

pub(super) fn has_long_token_run(s: &str) -> bool {
    const MIN_RUN: usize = 24;
    let is_token_char =
        |c: char| c.is_ascii_alphanumeric() || matches!(c, '+' | '/' | '_' | '-' | '=');
    let mut run = 0usize;
    for c in s.chars() {
        if is_token_char(c) {
            run += 1;
            if run >= MIN_RUN {
                return true;
            }
        } else {
            run = 0;
        }
    }
    false
}

/// A copy of `value`, replaced with [`SECRET_MARK`] if `name` is one of
/// [`UNCONDITIONAL_HEADER_NAMES`] or [`looks_like_header_secret`] thinks the
/// value looks like a credential, or with [`ADDRESS_MARK`] if [`holds_address`]
/// finds an address in it. Otherwise `value` is returned unchanged. Mirrors
/// `_redact_headers`'s per-header decision in `tools/toolbox/proxy.py`.
pub fn redact_header_value(name: &str, value: &str) -> String {
    let lname = name.to_ascii_lowercase();
    if UNCONDITIONAL_HEADER_NAMES.contains(&lname.as_str()) || looks_like_header_secret(name, value)
    {
        SECRET_MARK.to_string()
    } else if holds_address(value) {
        ADDRESS_MARK.to_string()
    } else {
        value.to_string()
    }
}
