//! Control selection: the first candidate whose final response satisfies `accept`.
use crate::fetch::Net;
use crate::probes;
use serde_json::{json, Value};

pub struct Control {
    pub path: Option<String>,
    pub status: Option<i64>,
    pub attempts: Vec<Value>,
    /// Set when a request failed (transport, timeout or budget).
    pub failed: bool,
}

fn accepts(rc: &Value, obs: &Value) -> bool {
    matches!(probes::evaluate(&rc["control"]["accept"], obs), Ok(Some(true)))
}

pub fn establish(net: &mut Net, rc: &Value) -> Control {
    let hops = rc["control"]["max_redirects"].as_i64().unwrap_or(0);
    let mut c = Control { path: None, status: None, attempts: Vec::new(), failed: false };
    let cands = rc["control"]["candidates"].as_array().into_iter().flatten();
    for cand in cands.filter_map(Value::as_str) {
        let Ok((obs, fin)) = net.follow("GET", cand, hops) else {
            c.failed = true;
            return c;
        };
        c.status = obs["status"].as_i64();
        let loc = obs["location"].as_str().and_then(|l| net.loc(l));
        if c.attempts.len() < 6 {
            c.attempts.push(json!({"path": fin, "status": c.status, "location_path": loc}));
        }
        if accepts(rc, &obs) {
            c.path = Some(fin);
            return c;
        }
    }
    c
}

/// Re-request the control once; None on request failure, else whether accept still holds.
pub fn bracket(net: &mut Net, rc: &Value, path: &str) -> Option<bool> {
    let (obs, _) = net.follow("GET", path, 0).ok()?;
    Some(accepts(rc, &obs))
}
