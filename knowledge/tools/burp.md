# Burp Suite Community (free, manual, GUI)

- Checks: manual interception proxy, repeater, intruder (throttled). No automated scanner in Community.
- Version/digest: latest official 2026.11.3, Linux x64 SHA-256 `6983437d0738ce532336133555b0b5ae8a4ce5068d69337e2705ed6e21ec802a`. Installer not kept (download hash mismatched); the director installs it user-level, steps in `ops/tools-data/burp/README.txt`.
- Data: project files stay on the director's machine; never commit them (they contain tokens).
- Agent use: none. The agent never drives Burp; it is the director's tool for manual WSTG checks the agent cannot automate.
- Limits: GUI only, not in the catalog, not loadable. Not an agent tool: do not point it at OC/production without approval.
