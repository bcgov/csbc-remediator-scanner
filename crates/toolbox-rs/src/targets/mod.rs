//! Strict parsing of one target host or URL (port of targets.py). No DNS, no network.
//! IP semantics follow Python 3.14 `ipaddress` (tables copied from it).

use crate::errors::{argv_err, R};
use crate::regex::fullmatch;

mod ip_ranges;
mod ip_parsing_v4;
mod ip_parsing_v6;
mod host_validation;
mod ip_classification;
mod host_classification;
mod url_parsing;

pub use ip_ranges::*;
use ip_parsing_v4::*;
pub use ip_parsing_v6::*;
pub use host_validation::*;
use ip_classification::*;
pub use host_classification::*;
pub use url_parsing::*;
