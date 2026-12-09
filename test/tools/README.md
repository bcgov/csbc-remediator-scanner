# Local Mode B tool checks

Run the focused checks from the repository root with Bash:

```sh
bash test/tools/test_connect.sh
bash test/tools/test_get_token.sh
```

Both suites put fake `curl`, `oc`, or HTTP responses first in `PATH`; they do
not contact a target, Kubernetes cluster, SSH host, Docker daemon, or token
issuer. The test endpoints use the reserved `.invalid` domain. Credentials and
tokens in the fixtures are synthetic test values only.

The connection tests cover invalid configuration before state creation,
transport/authentication/readiness classification, the bounded reconnect loop,
refusal to stop a PID without this run's ownership marker, and start/stop of
a worker with a fake tunnel command. The token tests
cover HTTP and response validation, opaque tokens, missing lifetimes in watch
mode, JWT expiry fallback and expired-token rejection, atomic output
preservation on failure, owner-only permissions, symlink
refusal, and secret/token redaction.

Both suites create an isolated run record. They check that missing context
prevents requests and setup side effects. They also break recording between
readiness requests, tunnel attempts or token refreshes and check that no next
request/attempt runs. Token watch must stop without retrying a failed control.

These are local fake-based checks, not live service integration or owner
acceptance. The real `oc`, `ssh`, Docker, curl/network, and OIDC issuer behavior
is not certified by these tests.
