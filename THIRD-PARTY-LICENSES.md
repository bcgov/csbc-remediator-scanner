# Third-party licenses

CSBC Remediator Scanner is licensed under Apache-2.0 (see [LICENSE](LICENSE) and
[NOTICE](NOTICE)). It uses the third-party components below. Each remains under its
own license; this file is informational and does not change those licenses.
Versions are the ones pinned in `requirements*.txt`, `apps/ui-web/package-lock.json`
and the `Cargo.lock` files.

## Python

| Package | Version | License | Use |
|---|---|---|---|
| [requests](https://github.com/psf/requests) | 2.32.5 | Apache-2.0 | HTTP client (`requirements.txt`) |
| [cvss](https://github.com/RedHatProductSecurity/cvss) | 3.6 | LGPL-3.0-or-later | CVSS scoring (`requirements.txt`) |
| [markdown-it-py](https://github.com/executablebooks/markdown-it-py) | 3.0.0 | MIT | Markdown rendering (`requirements.txt`) |
| [PyMuPDF](https://github.com/pymupdf/PyMuPDF) | 2.1 | AGPL-3.0 (or Artifex commercial) | **Optional** PDF reports (`requirements-optional.txt`); imported only by `tools/report_pdf.py` and not needed to run the engine |
| [Playwright for Python](https://github.com/microsoft/playwright-python) | not pinned | Apache-2.0 | **Optional**, imported lazily by the browser verification executor; installed in the verifier-browser container image, not here |

`cvss` is LGPL and is used as an unmodified, dynamically imported library.
If you redistribute a bundle that includes PyMuPDF, the AGPL-3.0 terms apply to that bundle.

## npm (`ui-web`, bundled into `runtime/ui_assets/v2/`)

Runtime dependencies shipped in the built UI: `react`, `react-dom`, `motion`,
`clsx`, `tailwind-merge`, `@radix-ui/react-slot`, `@radix-ui/react-tabs` (MIT),
`class-variance-authority` (Apache-2.0) and `tslib` (0BSD).

Build-time only (not shipped): `vite`, `@vitejs/plugin-react`, `tailwindcss`,
`@tailwindcss/vite` and `@types/*` (MIT), `typescript` (Apache-2.0),
`lightningcss` (MPL-2.0), `detect-libc` (Apache-2.0), `graceful-fs`
(BlueOak-1.0.0), `picocolors` (ISC), `source-map-js` (BSD-3-Clause).

The full list of 128 packages with versions and integrity hashes is in
`apps/ui-web/package-lock.json`. Run `cd apps/ui-web && npm ls --all` to list it.

## Rust crates

Used by `crates/garage2-rs`, `crates/layer-proxy-rs`, `crates/proxy-rs` and
`crates/toolbox-rs` (versions in each `Cargo.lock`). All are dual-licensed
**MIT OR Apache-2.0**: `serde`, `serde_core`, `serde_derive`, `serde_json`,
`sha2`, `digest`, `block-buffer`, `crypto-common`, `generic-array`, `cpufeatures`,
`cfg-if`, `libc`, `itoa`, `memchr`, `proc-macro2`, `quote`, `syn`, `typenum`,
`version_check` and `zmij`. `unicode-ident` is
**(MIT OR Apache-2.0) AND Unicode-3.0**. Run `cargo license` or `cargo deny` in a
crate directory to re-verify against the lock file.

## Fonts

| Asset | Location | License |
|---|---|---|
| BC Sans (Regular, Bold) from [bcgov/bc-sans](https://github.com/bcgov/bc-sans) | `ui-skin/fonts/` | SIL Open Font License 1.1; Copyright (c) 2015 Google Inc., Copyright (c) 2023 Province of B.C. The license text is in [ui-skin/fonts/BCSans-LICENSE.txt](ui-skin/fonts/BCSans-LICENSE.txt), beside the fonts. |

`tools/archify_*.mjs` read these same font files and embed them (base64) into
generated diagrams. The generated pages under `ops/` also embed JetBrains Mono
(SIL OFL 1.1).

## Generated diagrams (Archify)

`ops/*.html`, `ops/diagrams/find-prove-fix.svg`, `apps/ui-web/src/assets/find-prove-fix.svg`
and `runtime/ui_assets/v2/assets/find-prove-fix-*.svg` are produced by
[Archify](https://github.com/tt-a1i) (Copyright (c) 2026 tt-a1i, Copyright (c) 2025
Cocoon AI, Apache-2.0). Each file embeds Archify's own software notice. Archify can
render third-party brand icons, but none of these diagrams uses one, so the
brand-icon license tables (Simple Icons, OpenAI) were removed from the embedded
notice by `tools/archify_skin.mjs`. If a future diagram renders a brand mark, keep
that mark's license and review its terms before publishing. Brand names and logos
remain the property of their owners.

## Government of British Columbia marks

The B.C. government logo and Province wordmark are protected and are not licensed
under Apache-2.0. This repository does not include them: the unused `bc-logo.jpg`
copies were removed. Colours follow the public B.C. Design System. If a future
change adds an official mark, obtain permission from the Province and keep it
outside the Apache-licensed files.
