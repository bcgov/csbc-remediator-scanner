//! Runs a validated recipe against the target; the verdict comes only from verdict::decide.
use crate::control::{bracket, establish};
use crate::fetch::Net;
use crate::{refute, schema, verdict, R};
use serde_json::{json, Value};
use std::time::{Duration, Instant};

pub struct Cfg {
    pub host: String,
    pub port: u16,
    pub pinned: String,
    pub routes: Vec<String>,
    pub methods: Vec<String>,
    pub max_requests: i64,
    pub max_seconds: u64,
}

const LIMITS: [&str; 2] = [
    "Absence of a header is observed, not proven; confirmed means the claim survived the listed refutation attempts.",
    "Requests use only the methods the approved scope names through the recording proxy; no bodies stored.",
];

#[derive(Default)]
struct Acc {
    primary: Vec<Value>,
    attempts: Vec<Value>,
    refs: Vec<Value>,
    checks: Vec<Value>,
}

/// Primary probe repeats, then every refutation. Err(()) means incomplete.
fn exercise(net: &mut Net, rc: &Value, cpath: &str, acc: &mut Acc) -> Result<(), ()> {
    let repeats = rc["stability"]["repeats"].as_i64().unwrap_or(1);
    let method = rc["method"].as_str().unwrap_or("GET");
    for _ in 0..repeats {
        let (obs, _) = net.follow_as(rc["origin"].as_str(), method, cpath, 0)?;
        let seen = match crate::probes::evaluate(&rc["hypothesis"]["prediction"], &obs) {
            Ok(Some(b)) => b,
            _ => return Err(()),
        };
        acc.primary.push(json!(seen));
        let outcome = if seen { "observed" } else { "not_observed" };
        acc.checks.push(json!({"kind": "probe", "http_status": obs["status"], "outcome": outcome}));
    }
    for a in rc["refutations"].as_array().into_iter().flatten() {
        let (outcome, reproduced, status) = refute::run(net, a, cpath)?;
        let write = a["method"].as_str().map_or(false, |m| crate::methods::WRITE.contains(&m));
        let required = !write && rc["required"].as_array().map_or(false, |r| r.contains(&a["id"]));
        acc.refs.push(json!({"id": a["id"], "kind": a["kind"], "outcome": outcome}));
        acc.attempts.push(json!({"id": a["id"], "kind": a["kind"], "outcome": outcome,
            "on_refute": a["on_refute"], "reproduced": reproduced, "required": required, "write": write}));
        acc.checks.push(json!({"kind": "refutation", "id": a["id"], "http_status": status, "outcome": outcome}));
    }
    Ok(())
}

fn blocked() -> R<Value> {
    let v = verdict::decide(&json!({"invalid": true}))?;
    Ok(json!({"status": v["status"], "reason": v["reason"], "limitations": LIMITS}))
}

pub fn run(cfg: &Cfg, recipe: &Value) -> R<Value> {
    let Ok((rc, _)) = schema::validate_recipe(recipe, &cfg.routes, &cfg.methods, cfg.max_requests) else {
        return blocked();
    };
    let deadline = Instant::now() + Duration::from_secs(cfg.max_seconds);
    let mut net = Net { host: cfg.host.clone(), port: cfg.port, pinned: cfg.pinned.clone(),
        routes: cfg.routes.clone(), methods: cfg.methods.clone(), used: 0, budget: cfg.max_requests, deadline, origin: None };
    let ctl = establish(&mut net, &rc);
    let (mut acc, mut incomplete, mut lost) = (Acc::default(), ctl.failed, false);
    let outcome = if ctl.path.is_some() { "passed" } else { "failed" };
    if ctl.status.is_some() {
        acc.checks.push(json!({"kind": "control", "http_status": ctl.status, "outcome": outcome}));
    }
    if let Some(p) = &ctl.path {
        incomplete = exercise(&mut net, &rc, p, &mut acc).is_err();
        match if incomplete { None } else { bracket(&mut net, &rc, p) } {
            Some(ok) => {
                lost = !ok;
                let o = if ok { "passed" } else { "failed" };
                acc.checks.push(json!({"kind": "control", "outcome": o}));
            }
            None => incomplete = true,
        }
    }
    if incomplete {
        acc.checks.push(json!({"kind": "execution", "outcome": "incomplete"}));
    }
    let agree = acc.primary.windows(2).all(|w| w.first() == w.get(1));
    let v = verdict::decide(&json!({"invalid": false, "control_established": ctl.path.is_some(),
        "incomplete": incomplete, "control_lost": lost, "primary": acc.primary,
        "attempts": acc.attempts}))?;
    let h = &rc["hypothesis"];
    Ok(json!({"status": v["status"], "reason": v["reason"],
        "hypothesis": {"id": h["id"], "scope": h["scope"]},
        "control": {"established": ctl.path.is_some(), "path": ctl.path,
            "final_status": ctl.status, "attempts": ctl.attempts},
        "refutations": acc.refs,
        "stability": {"repeats": rc["stability"]["repeats"], "agree": agree},
        "requests_used": net.used, "budget": net.budget, "checks": acc.checks, "limitations": LIMITS}))
}
