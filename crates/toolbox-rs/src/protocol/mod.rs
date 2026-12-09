//! The frozen stdin/stdout protocol of `csbc-toolbox-gate`.
//! One JSON request on stdin, one JSON line on stdout.
//! Exit 0 allow, 2 deny, 3 error in the request itself (unreadable, too big, not JSON).

use crate::argv::{build_argv, default_values, Value};
use crate::catalog::load_catalog;
use crate::errors::{request_err, Fault, R};
use crate::gate::check_parser_gate;
use crate::json::J;
use crate::scope::{authorize, parse_approval, Fact};
use crate::timeutil::{format_stamp, now_micros, parse_clock};
use serde_json::{json, Value as Json};
use std::collections::BTreeMap;
use std::io::Read;

mod request_reading;
mod protocol_check;

use request_reading::*;
pub use protocol_check::*;
