use garage2_rs::{cli, g, probes, schema, verdict, DEFAULT_MAX_REQUESTS, R};
use serde_json::{json, Value};
use std::io::{Read, Write};

fn parse_validate(args: &[String]) -> R<(Vec<String>, Vec<String>, i64)> {
    let (mut routes, mut max, mut methods) = (None, DEFAULT_MAX_REQUESTS, None);
    let mut it = args.iter();
    while let Some(k) = it.next() {
        let v = it.next().ok_or_else(|| format!("missing value for {k}"))?;
        match k.as_str() {
            "--routes" => routes = Some(v.split(',').map(String::from).collect()),
            "--methods" => methods = Some(v.as_str()),
            "--max-requests" => {
                max = v.parse().map_err(|_| "--max-requests: expected an integer".to_string())?
            }
            _ => return Err(format!("unknown argument: {k}")),
        }
    }
    let routes = routes.ok_or_else(|| "--routes is required".to_string())?;
    Ok((routes, garage2_rs::methods::parse(methods)?, max))
}

fn run(args: &[String]) -> R<Value> {
    if args.get(1).map(String::as_str) == Some("verify") {
        return cli::verify(args.get(2..).unwrap_or(&[]));
    }
    let mut raw = String::new();
    std::io::stdin().read_to_string(&mut raw).map_err(|e| format!("stdin: {e}"))?;
    let input: Value = serde_json::from_str(&raw).map_err(|e| format!("stdin: invalid JSON: {e}"))?;
    let rest = args.get(2..).unwrap_or(&[]);
    match args.get(1).map(String::as_str) {
        Some("decide") if rest.is_empty() => verdict::decide(&input),
        Some("validate") => {
            let (routes, methods, max) = parse_validate(rest)?;
            let (recipe, n) = schema::validate_recipe(&input, &routes, &methods, max)?;
            Ok(json!({"recipe": recipe, "worst_case_requests": n}))
        }
        Some("probe") if rest.is_empty() => {
            let m = input.as_object().ok_or("probe: expected an object")?;
            let res = probes::evaluate(g(m, "expectation"), g(m, "observation"))?;
            Ok(res.map_or(Value::Null, Value::Bool))
        }
        _ => Err("usage: garage2 decide | validate --routes A,B [--methods A,B] [--max-requests N] | probe | verify --target-host H --target-port P --pinned-host HOST --routes A,B [--methods A,B] --max-requests N --max-seconds S --recipe F --meta F --out DIR".into()),
    }
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    match run(&args) {
        Ok(v) => {
            let _ = writeln!(std::io::stdout(), "{v}");
        }
        Err(e) => {
            let _ = writeln!(std::io::stderr(), "{}", e.replace('\n', " "));
            std::process::exit(2);
        }
    }
}
