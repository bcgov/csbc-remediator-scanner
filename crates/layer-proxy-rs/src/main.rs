mod check;
mod cli;
mod filehash;
mod manifest;
mod pathing;
mod readlog;
mod verdict;

#[cfg(test)]
mod tests;

use std::process::ExitCode;
use verdict::{Kind, Verdict};

const EXIT_OK: u8 = 0;
const EXIT_USAGE: u8 = 2;

fn main() -> ExitCode {
    let argv: Vec<String> = std::env::args().skip(1).collect();
    match cli::parse(&argv) {
        Ok(args) => {
            println!("{}", check::run(&args).to_json());
            ExitCode::from(EXIT_OK)
        }
        Err(reason) => {
            println!("{}", Verdict::deny(Kind::UsageError, "", "", &reason).to_json());
            ExitCode::from(EXIT_USAGE)
        }
    }
}
