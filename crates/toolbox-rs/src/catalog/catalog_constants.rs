use super::*;

pub const TIER_REFUSED: &str = "tier 2 and tier 3 tools are not supported in this version";

pub(super) const MAX_CATALOG_BYTES: u64 = 1_048_576;

pub(super) const MAX_OUTPUT_LIMIT: i128 = 16 * 1_048_576;

pub(super) const MAX_TMPFS_MB: i128 = 512;

/// The only placeholder names; each has a typed validator in argv.rs.
pub const PLACEHOLDER_TYPES: [&str; 9] =
    ["target_host", "target_url", "port_list", "max_rate", "host_timeout_s", "max_minutes", "spider_minutes", "openapi_url", "http_methods"];

/// DEV: the one dash token that may hold a placeholder (ZAP -z value, split by shlex in the image).
pub const OPENAPI_TOKEN: &str = "-Xmx2g -config selenium.firefoxBinary=/bin/false -openapiurl {openapi_url}"; // heap + DOM XSS cannot launch Firefox (csbc-cnh.7.10)

pub(super) const TOP_KEYS: [&str; 6] = ["schema_version", "rules", "tools", "http_methods", "scan_modes", "gated_capabilities"];

pub(super) const RULE_KEYS: [&str; 2] = ["model_gets_shell", "free_form_args"];

pub(super) const TOOL_KEYS: [&str; 16] = [
    "id", "tier", "enabled_default", "loadable", "image", "argv_template", "flag_deny_list",
    "required_approvals", "limits", "network_policy", "parser", "tmpfs", "parser_status",
    "container_user", "output", "workdir",
];

pub(super) const OPTIONAL_TOOL_KEYS: [&str; 5] = ["tmpfs", "parser_status", "container_user", "output", "workdir"];

pub(super) const LIMIT_INT_KEYS: [&str; 7] = [
    "max_seconds", "max_packets_per_second", "max_requests_per_second", "max_requests_total",
    "max_output_bytes", "max_hosts", "max_ports",
];

pub(super) const PARSER_VALIDATION: [&str; 3] = ["unimplemented", "fixture_validated", "live_validated"];

pub(super) const BINARY: &str = "^/?[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$";

pub(super) const TMPFS_PATH: &str = "^/[A-Za-z0-9_][A-Za-z0-9_./-]{0,127}$";

pub(super) const CONTAINER_USER: &str = "^[1-9][0-9]{3,6}:[1-9][0-9]{3,6}$";

pub(super) const OUT_FILE_NAME: &str = "^[A-Za-z0-9_][A-Za-z0-9_.-]{0,63}$";

/// The numeric limits the gate reads. `None` is absent or null.
#[derive(Debug, Default)]
pub struct Limits {
    pub max_seconds: Option<i64>,
    pub max_packets_per_second: Option<i64>,
    pub max_requests_per_second: Option<i64>,
    pub max_requests_total: Option<i64>,
    pub max_output_bytes: Option<i64>,
    pub max_ports: Option<i64>,
}

impl Limits {
    /// `limits.get("max_packets_per_second") or limits.get("max_requests_per_second")`
    pub fn rate(&self) -> Option<i64> {
        self.max_packets_per_second.filter(|n| *n != 0).or(self.max_requests_per_second.filter(|n| *n != 0))
    }
}

#[derive(Debug)]
pub struct Tool {
    pub id: String,
    pub tier: i64,
    pub enabled_default: bool,
    pub loadable: bool,
    pub template: Vec<String>,
    pub deny_list: Vec<String>,
    pub required_approvals: Vec<String>,
    pub limits: Limits,
    pub egress_mode: String,
    pub oc_tunnel: bool,
    pub parser_validation: String,
}

impl Tool {
    pub fn placeholders(&self) -> Vec<String> {
        placeholders_of(&self.template)
    }
    pub fn literals(&self) -> Vec<String> {
        self.template.iter().filter(|t| placeholders_in(t).is_empty()).cloned().collect()
    }
}

pub struct Catalog {
    pub tools: HashMap<String, Tool>,
}
