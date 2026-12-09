use serde_json::{json, Value};

pub const VERDICT_ALLOW: &str = "allow";
pub const VERDICT_DENY: &str = "deny";

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Kind {
    Ok,
    UnknownLayer,
    PathError,
    ReadError,
    ManifestError,
    NotAccepted,
    HashMismatch,
    LogError,
    UsageError,
}

impl Kind {
    pub fn as_str(self) -> &'static str {
        match self {
            Kind::Ok => "Ok",
            Kind::UnknownLayer => "UnknownLayer",
            Kind::PathError => "PathError",
            Kind::ReadError => "ReadError",
            Kind::ManifestError => "ManifestError",
            Kind::NotAccepted => "NotAccepted",
            Kind::HashMismatch => "HashMismatch",
            Kind::LogError => "LogError",
            Kind::UsageError => "UsageError",
        }
    }
}

#[derive(Clone, Debug)]
pub struct Verdict {
    pub kind: Kind,
    pub layer: String,
    pub path: String,
    pub sha256: Option<String>,
    pub accepted_by: Option<String>,
    pub reason: String,
}

impl Verdict {
    pub fn deny(kind: Kind, layer: &str, path: &str, reason: &str) -> Self {
        Verdict {
            kind,
            layer: layer.to_string(),
            path: path.to_string(),
            sha256: None,
            accepted_by: None,
            reason: reason.to_string(),
        }
    }

    pub fn with_sha(mut self, sha256: &str) -> Self {
        self.sha256 = Some(sha256.to_string());
        self
    }

    pub fn word(&self) -> &'static str {
        if self.kind == Kind::Ok {
            VERDICT_ALLOW
        } else {
            VERDICT_DENY
        }
    }

    pub fn to_json(&self) -> String {
        let value: Value = json!({
            "verdict": self.word(),
            "kind": self.kind.as_str(),
            "layer": self.layer,
            "path": self.path,
            "sha256": self.sha256,
            "accepted_by": self.accepted_by,
            "reason": self.reason,
        });
        value.to_string()
    }

    pub fn to_log_json(&self, ts_unix: u64) -> String {
        let value: Value = json!({
            "ts_unix": ts_unix,
            "layer": self.layer,
            "path": self.path,
            "sha256": self.sha256,
            "verdict": self.word(),
            "kind": self.kind.as_str(),
        });
        value.to_string()
    }
}
