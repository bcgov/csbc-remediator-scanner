use crate::cli::Args;
use crate::verdict::{Kind, Verdict};
use crate::{filehash, manifest, pathing, readlog};
use std::path::Path;

pub const LAYERS: [&str; 5] = ["identity", "workflow", "knowledge", "capabilities", "governance"];

pub fn run(args: &Args) -> Verdict {
    let verdict = evaluate(args);
    match readlog::append(&args.read_log, &verdict) {
        Ok(()) => verdict,
        Err(reason) => {
            let denied = Verdict::deny(Kind::LogError, &args.layer, &args.file, &reason);
            match verdict.sha256 {
                Some(sha) => denied.with_sha(&sha),
                None => denied,
            }
        }
    }
}

pub fn evaluate(args: &Args) -> Verdict {
    let (layer, file) = (args.layer.as_str(), args.file.as_str());
    let deny = |kind, reason: &str| Verdict::deny(kind, layer, file, reason);
    if !LAYERS.contains(&layer) {
        return deny(Kind::UnknownLayer, "unknown layer");
    }
    let resolved = match pathing::resolve(&args.root, file) {
        Ok(p) => p,
        Err(e) => return deny(Kind::PathError, &e),
    };
    let bytes = match filehash::read_capped(&resolved) {
        Ok(b) => b,
        Err(e) => return deny(Kind::ReadError, &e),
    };
    let sha = filehash::sha256_hex(&bytes);
    let denied = |kind, reason: &str| deny(kind, reason).with_sha(&sha);
    let manifest = match manifest::load(Path::new(&args.manifest)) {
        Ok(m) => m,
        Err(e) => return denied(Kind::ManifestError, &e),
    };
    let entry = match manifest.find(layer, file, &sha) {
        Some(e) => e,
        None => return denied(Kind::NotAccepted, "file not in manifest"),
    };
    if entry.sha256 != sha {
        return denied(Kind::HashMismatch, "sha256 differs from accepted version");
    }
    if !manifest::valid_accepted_by(&entry.accepted_by) {
        return denied(Kind::ManifestError, "invalid accepted_by");
    }
    let mut ok = denied(Kind::Ok, "accepted");
    ok.accepted_by = Some(entry.accepted_by.clone());
    ok
}
