//! Build an argv only from a catalog template and typed values (port of argv.py).
//! Messages name a placeholder and a reason; they never echo a value.

use crate::catalog::{placeholders_of, Tool, OPENAPI_TOKEN, PLACEHOLDER_TYPES};
use crate::denylist::first_denied;
use crate::errors::{argv_err, R};
use crate::regex::fullmatch;
use crate::scope::{route_allows, ApprovedScope};
use crate::targets::{parse_port_str, parse_url, validate_host, Url};
use std::collections::BTreeMap;

mod value_rules;
mod value_validation;
mod argv_builder;
mod final_argv_check;

pub use value_rules::*;
pub use value_validation::*;
pub use argv_builder::*;
pub use final_argv_check::*;
