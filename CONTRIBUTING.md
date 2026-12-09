# Contributing

Thanks for your interest in CSBC Remediator Scanner.

## Ground rules

- Read [AGENTS.md](AGENTS.md), [identity/AGENTS.md](identity/AGENTS.md) and
  [governance/rules.md](governance/rules.md) before changing behaviour.
- This tool performs active security testing. Only test systems you are
  authorized to test. Never commit real credentials, tokens, scan evidence or
  data from production systems.
- Report vulnerabilities privately; see [SECURITY.md](SECURITY.md).
- By participating you agree to the [Code of Conduct](CODE_OF_CONDUCT.md).

## Workflow

1. Open an issue to discuss significant changes.
2. Fork the repository and branch from `main`.
3. Make focused changes and add or update tests.
4. Run the tests:

   ```sh
   python3 -m pip install -r requirements.txt
   python3 -m unittest discover -s test/runtime -p 'test_*.py' -t test/runtime
   node --test evaluation/test_control_center.mjs
   python3 tools/check_md_links.py
   ```

   Each Rust crate (`crates/garage2-rs`, `crates/layer-proxy-rs`, `crates/proxy-rs`,
   `crates/toolbox-rs`) uses `cargo test --locked`.
5. Open a pull request against `main`. CI and secret scanning must pass.

## License

Contributions are licensed under the [Apache License 2.0](LICENSE). You
confirm you have the right to submit your contribution under that license.
