//! Error kinds and the name patterns shared by the modules (port of errors.py).

use crate::regex::fullmatch;

#[derive(Debug, Clone, Copy, PartialEq)]
pub enum Kind {
    Catalog,
    Scope,
    Argv,
    Gate,
    Request,
    Runner,
}

impl Kind {
    pub fn name(self) -> &'static str {
        match self {
            Kind::Catalog => "CatalogError",
            Kind::Scope => "ScopeError",
            Kind::Argv => "ArgvError",
            Kind::Gate => "GateError",
            Kind::Request => "RequestError",
            Kind::Runner => "RunnerError",
        }
    }
}

/// A refusal: the kind plus the exact Python message text.
#[derive(Debug)]
pub struct Fault {
    pub kind: Kind,
    pub reason: String,
}

pub type R<T> = Result<T, Fault>;

fn fault(kind: Kind, msg: impl Into<String>) -> Fault {
    Fault { kind, reason: msg.into() }
}

pub fn catalog_err(msg: impl Into<String>) -> Fault {
    fault(Kind::Catalog, msg)
}
pub fn scope_err(msg: impl Into<String>) -> Fault {
    fault(Kind::Scope, msg)
}
pub fn argv_err(msg: impl Into<String>) -> Fault {
    fault(Kind::Argv, msg)
}
pub fn gate_err(msg: impl Into<String>) -> Fault {
    fault(Kind::Gate, msg)
}
pub fn request_err(msg: impl Into<String>) -> Fault {
    fault(Kind::Request, msg)
}
pub fn runner_err(msg: impl Into<String>) -> Fault {
    fault(Kind::Runner, msg)
}

pub const NAME: &str = "^[a-z][a-z0-9_]{0,63}$";
pub const RUN_ID: &str = "^[A-Za-z0-9][A-Za-z0-9_.-]{0,62}$";
pub const DIGEST: &str = "^sha256:[0-9a-f]{64}$";
pub const EGRESS_RULE: &str = "^[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}$";
pub const OC_TUNNEL: &str = "^oc-[a-z0-9-]{1,40}$";
pub const LAB_CONTAINER: &str = "^[A-Za-z0-9][A-Za-z0-9_-]{0,62}$";

pub fn is_name(s: &str) -> bool {
    fullmatch(NAME, s)
}
