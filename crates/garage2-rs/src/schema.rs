//! Validation of garage2.recipe/v1 recipes (pure, no I/O).
use crate::methods::{allowed, WRITE};
use crate::probes::disjoint;
use crate::refute::derived_kind;
use crate::verdict::worst_case_requests;
use crate::grammar::{ck, expect, id, int, obj, path, text_ok};
use crate::{g, CANDIDATES, KINDS, ORIGINS, R, REFUTATIONS, SCHEMA};
use serde_json::{json, Map, Value};

const TOP: [&str; 10] = ["schema", "recipe_ref", "identity_ref", "hypothesis", "control",
    "stability", "refutations", "required", "origin", "method"];
const REF: [&str; 9] = ["id", "kind", "method", "path", "follow", "valid_if", "refutes_if",
    "on_refute", "origin"];

fn refutation(a: &mut Value, pred: &Map<String, Value>, routes: &[String], methods: &[String], pm: &str) -> R<()> {
    let (follow, on, dk) = {
        let m = obj(a, &REF, "refutation", &["follow", "on_refute", "origin"])?;
        ck(origin_ok(m), "refutation.origin: not an approved probe origin")?;
        id(g(m, "id"))?;
        let (kind, method) = (g(m, "kind").as_str().unwrap_or(""), g(m, "method").as_str());
        ck(KINDS.contains(&kind) && method.map_or(false, |x| allowed(methods, x)), "refutation: kind or method")?;
        path(g(m, "path"), routes, true)?;
        let follow = int(m.get("follow").unwrap_or(&json!(0)), 0, 2, "refutation.follow")?;
        ck(follow == 0 || !method.map_or(false, |x| WRITE.contains(&x)), "refutation: write methods need follow 0")?;
        expect(g(m, "valid_if"), &["status_class", "header", "meta_csp"], "valid_if")?;
        let refutes = expect(g(m, "refutes_if"), &["header", "meta_csp"], "refutes_if")?;
        ck(disjoint(pred, refutes), "refutes_if not provably disjoint from prediction")?;
        let on = m.get("on_refute").map_or(Some("not_reproduced"), Value::as_str);
        let on = on.filter(|o| matches!(*o, "not_reproduced" | "undetermined"));
        let on = on.ok_or("recipe: refutation.on_refute: invalid")?;
        let mut probe = m.clone();
        if method == Some(pm) {
            probe.insert("method".to_string(), json!("GET"));
        }
        let dk = derived_kind(&Value::Object(probe));
        ck(!(dk == "meta" && method == Some("HEAD")), "refutation: HEAD cannot evaluate meta_csp")?;
        (follow, if dk == "method" { "undetermined" } else { on }.to_string(), dk)
    };
    if let Some(m) = a.as_object_mut() {
        m.insert("kind".to_string(), json!(dk));
        m.insert("follow".to_string(), json!(follow));
        m.insert("on_refute".to_string(), json!(on));
    }
    Ok(())
}
/// Method of the primary probe: GET by default, OPTIONS only when allowed (CORS preflight).
pub fn primary_method(r: &Map<String, Value>, methods: &[String]) -> R<String> {
    let m = r.get("method").map_or(Some("GET"), Value::as_str);
    ck(m.map_or(false, |x| matches!(x, "GET" | "OPTIONS") && allowed(methods, x)), "method: expected GET or OPTIONS")?;
    Ok(m.unwrap_or("GET").to_string())
}
fn origin_ok(m: &Map<String, Value>) -> bool {
    m.get("origin").map_or(true, |o| o.as_str().map_or(false, |s| ORIGINS.contains(&s)))
}
fn unique(items: &[Value]) -> bool {
    items.iter().enumerate().all(|(i, x)| !items.iter().skip(i + 1).any(|y| x == y))
}
/// Return the normalized recipe and its worst-case request count, or the first error.
pub fn validate_recipe(recipe: &Value, routes: &[String], methods: &[String], max_requests: i64) -> R<(Value, i64)> {
    let r = obj(recipe, &TOP, "root", &["origin", "method"])?;
    ck(origin_ok(r), "origin: not an approved probe origin")?;
    ck(g(r, "schema").as_str() == Some(SCHEMA), "schema: unsupported version")?;
    id(g(r, "recipe_ref"))?;
    id(g(r, "identity_ref"))?;
    let h = obj(g(r, "hypothesis"), &["id", "scope", "claim", "prediction"], "hypothesis", &[])?;
    id(g(h, "id"))?;
    ck(matches!(g(h, "scope").as_str(), Some("route" | "origin")), "hypothesis.scope: expected route or origin")?;
    ck(g(h, "claim").as_str().map_or(false, text_ok), "claim: invalid text")?;
    let pred = expect(g(h, "prediction"), &["header", "meta_csp"], "prediction")?.clone();
    let c = obj(g(r, "control"), &["candidates", "accept", "max_redirects"], "control", &[])?;
    let cands = g(c, "candidates").as_array().filter(|a| (CANDIDATES.0..=CANDIDATES.1).contains(&a.len()));
    let cands = cands.ok_or("recipe: control.candidates: expected 1-3")?;
    for p in cands {
        path(p, routes, false)?;
    }
    ck(unique(cands), "control.candidates: duplicate path")?;
    expect(g(c, "accept"), &["status_class", "header"], "control.accept")?;
    int(g(c, "max_redirects"), 0, 2, "control.max_redirects")?;
    int(g(obj(g(r, "stability"), &["repeats"], "stability", &[])?, "repeats"), 1, 3, "stability.repeats")?;
    let refs = g(r, "refutations").as_array().filter(|a| (REFUTATIONS.0..=REFUTATIONS.1).contains(&a.len()));
    let refs = refs.ok_or("recipe: refutations: expected 2-6 attempts")?;
    let mut norm = refs.clone();
    let pm = primary_method(r, methods)?;
    for a in norm.iter_mut() {
        refutation(a, &pred, routes, methods, &pm)?;
    }
    let ids: Vec<Value> = norm.iter().map(|a| a["id"].clone()).collect();
    ck(unique(&ids), "refutations: unique ids required")?;
    let wr: Vec<&Value> = norm.iter().filter(|a| a["method"].as_str().map_or(false, |m| WRITE.contains(&m))).map(|a| &a["id"]).collect();
    let req = g(r, "required").as_array().filter(|q| unique(q) && q.iter().all(|x| ids.contains(x) && !wr.contains(&x)));
    ck(req.is_some(), "required: subset of non-write refutation ids")?;
    let mut out = recipe.clone();
    if let Some(m) = out.as_object_mut() {
        m.insert("refutations".to_string(), Value::Array(norm));
    }
    let n = worst_case_requests(&out).unwrap_or(i64::MAX);
    ck(n <= max_requests, "worst-case request count exceeds max_requests")?;
    Ok((out, n))
}
