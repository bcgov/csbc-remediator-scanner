//! Load and validate the tool catalog (port of catalog.py). One fault refuses the whole catalog.

use crate::denylist::matches_deny;
use crate::errors::{catalog_err, is_name, DIGEST, EGRESS_RULE, R};
use crate::json::J;
use crate::regex::fullmatch;
use std::collections::HashMap;
use std::io::Read;

mod catalog_constants;
mod catalog_lookup;
mod parse_template;
mod parse_output;
mod validate_tool;
mod validate_tool_sections;
mod load_catalog;

pub use catalog_constants::*;
pub use catalog_lookup::*;
use parse_template::*;
use parse_output::*;
use validate_tool::*;
use validate_tool_sections::*;
pub use load_catalog::*;
