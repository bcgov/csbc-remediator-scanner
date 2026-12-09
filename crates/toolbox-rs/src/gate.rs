//! Parser gate (port of the pure `check_parser_gate` of gate.py). The image gate reads
//! decision files and stays in Python.

use crate::catalog::Tool;
use crate::errors::{gate_err, R};
use crate::scope::ApprovedScope;

fn rank(status: &str) -> i32 {
    match status {
        "fixture_validated" => 1,
        "live_validated" => 2,
        _ => 0,
    }
}

/// Refuse a run whose parser was not checked far enough. Returns the parser status.
pub fn check_parser_gate(tool: &Tool, scope: &ApprovedScope) -> R<String> {
    let have = tool.parser_validation.as_str();
    let dev = std::env::var("CSBC_PARSER_DEV").map(|v| v == "1").unwrap_or(false);
    let need = if scope.placeholder || dev { "fixture_validated" } else { "live_validated" };
    if rank(have) < rank(need) {
        return Err(gate_err(format!(
            "parser gate: the parser of {} is {have}; a run with this approval needs {need} (catalog field parser_status)",
            tool.id
        )));
    }
    Ok(have.to_string())
}
