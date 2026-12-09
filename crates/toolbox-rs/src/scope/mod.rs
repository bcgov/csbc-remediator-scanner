//! Approval parsing and scope checks (port of scope.py).

use crate::catalog::{Tool, TIER_REFUSED};
use crate::errors::{argv_err, is_name, scope_err, Fault, Kind, EGRESS_RULE, LAB_CONTAINER, OC_TUNNEL, R, RUN_ID};
use crate::json::J;
use crate::regex::fullmatch;
use crate::secrets::looks_secret;
use crate::targets::{classify_host, is_bare_name, is_lab_host, parse_port_int, parse_url, validate_host, Url};
use crate::timeutil::parse_approval_time;
use std::collections::BTreeSet;

mod scope_constants;
mod parse_target;
mod parse_approval;
mod authorize;

pub use scope_constants::*;
use parse_target::*;
pub use parse_approval::*;
pub use authorize::*;
