use super::*;

pub(super) const MAX_APPROVAL_BYTES: usize = 65_536;

pub(super) const MAX_VALIDITY_MICROS: i64 = 24 * 3600 * 1_000_000;

pub const PLACEHOLDER_LABEL: &str =
    "PLACEHOLDER APPROVAL: synthetic lab only. It is not an attestation and not real authorization.";

pub(super) const ALLOWED_METHODS: [&str; 4] = ["GET", "HEAD", "OPTIONS", "n/a"];

pub(super) const DATA_CLASSES: [&str; 5] = ["synthetic", "public", "internal", "confidential", "restricted"];

pub(super) const NETWORK_CLASSES: [&str; 3] = ["public", "private", "metadata"];

pub(super) const KEYS: [&str; 14] = [
    "schema_version", "run_id", "tool", "target", "route", "method", "data_class", "identity_ref",
    "limits", "approver", "issued_at", "expires_at", "approvals", "placeholder",
];

pub(super) const OPTIONAL: [&str; 4] = ["network_class", "egress_rule_id", "lab_container", "oc_tunnel"];

pub(super) const LIMIT_KEYS: [&str; 4] = ["max_seconds", "max_rate", "max_requests_total", "max_output_bytes"];

pub(super) const APPROVER: &str = "^[A-Za-z0-9@_. -]{1,64}$";

pub(super) const IDENTITY: &str = "^(?:none|[A-Za-z0-9][A-Za-z0-9_.:-]{0,63})$";

pub(super) const ROUTE: &str = "^(?:n/a|/[A-Za-z0-9._~/%-]{0,200})$";

#[derive(Debug)]
pub struct ApprovedScope {
    pub run_id: String,
    pub tool: String,
    pub host: String,
    pub ports: Vec<i64>,
    pub url: Option<Url>,
    pub route: String,
    pub method: String,
    pub data_class: String,
    pub identity_ref: String,
    pub limits: Vec<(String, i64)>,
    pub approver: String,
    pub issued_at: i64,
    pub expires_at: i64,
    pub approvals: Vec<String>,
    pub placeholder: bool,
    pub network_class: String,
    pub egress_rule_id: Option<String>,
    pub lab_container: Option<String>,
    pub oc_tunnel: Option<String>,
}

impl ApprovedScope {
    pub fn labels(&self) -> Vec<&'static str> {
        if self.placeholder { vec![PLACEHOLDER_LABEL] } else { Vec::new() }
    }

    pub fn limit(&self, key: &str) -> Option<i64> {
        self.limits.iter().find(|(k, _)| k == key).map(|(_, v)| *v)
    }
}

pub(super) fn scan_secrets(value: &J, path: &str) -> R<()> {
    match value {
        J::Str(s) if looks_secret(s) => Err(scope_err(format!("{path}: looks like a credential; refused"))),
        J::Obj(pairs) => pairs.iter().try_for_each(|(k, v)| scan_secrets(v, &format!("{path}.{k}"))),
        J::Arr(items) => items.iter().try_for_each(|v| scan_secrets(v, path)),
        _ => Ok(()),
    }
}

pub(super) fn parse_time(value: &J, field: &str) -> R<i64> {
    let text = value.as_str().ok_or_else(|| scope_err(format!("approval.{field}: must be an ISO 8601 time with a zone")))?;
    parse_approval_time(text).map_err(|shape| {
        if shape {
            scope_err(format!("approval.{field}: must be an ISO 8601 time with a zone"))
        } else {
            scope_err(format!("approval.{field}: invalid time"))
        }
    })
}

/// `ArgvError` raised inside the target block becomes `approval.target: <message>`.
pub(super) fn wrap_target(error: Fault) -> Fault {
    if error.kind == Kind::Argv {
        scope_err(format!("approval.target: {}", error.reason))
    } else {
        error
    }
}
