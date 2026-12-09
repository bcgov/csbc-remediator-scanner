#!/usr/bin/env python3
"""Build a Postman v2.1 collection and environments from the Example service swagger.

usage: postman_collection.py SWAGGER_JSON OUT_DIR
The lab password is never written: pass it at run time, e.g.
  newman run example-service.postman_collection.json -e sandbox.postman_environment.json \
    --env-var password="$(cat ~/.config/csbc-remediator-scanner/example-lab-user.password)"
"""
import json
import re
import sys
from pathlib import Path

METHODS = ("get", "head", "options", "post", "put", "delete", "patch")
LOGIN = """if (!pm.environment.get('token')) {
  pm.sendRequest({url: pm.environment.get('token_url'), method: 'POST',
    header: {'Content-Type': 'application/x-www-form-urlencoded'},
    body: {mode: 'urlencoded', urlencoded: [
      {key: 'grant_type', value: 'password'},
      {key: 'client_id', value: pm.environment.get('client_id')},
      {key: 'username', value: pm.environment.get('username')},
      {key: 'password', value: pm.environment.get('password')}]}},
    (err, res) => pm.environment.set('token', res.json().access_token));
}"""
ENVS = {
    "sandbox": ("http://127.0.0.1:5002", "http://127.0.0.1:18091"),
    "oc-example-service": ("http://127.0.0.1:18089", "http://127.0.0.1:18090"),
}
USER = "11111111-1111-1111-1111-111111111111@idir"


def item(path, method, op):
    url = re.sub(r"\{(\w+)\}", r":\1", path)
    return {
        "name": f"{method.upper()} {path}",
        "request": {
            "method": method.upper(),
            "header": [],
            "url": {
                "raw": "{{base_url}}" + url,
                "host": ["{{base_url}}"],
                "path": [p for p in url.split("/") if p],
                "variable": [{"key": k, "value": "1"} for k in re.findall(r":(\w+)", url)],
            },
        },
    }


def collection(spec):
    items = [item(p, m, o) for p, ops in spec.get("paths", {}).items()
             for m, o in ops.items() if m in METHODS]
    return {
        "info": {"name": "Example service API", "schema":
                 "https://schema.getpostman.com/json/collection/v2.1.0/collection.json"},
        "auth": {"type": "bearer", "bearer": [{"key": "token", "value": "{{token}}"}]},
        "event": [{"listen": "prerequest",
                   "script": {"type": "text/javascript", "exec": LOGIN.split("\n")}}],
        "item": items,
    }


def environment(name, base, token_base):
    values = {"base_url": base, "username": USER, "client_id": "example-lab",
              "token_url": token_base + "/realms/example-service/protocol/openid-connect/token",
              "password": "", "token": ""}
    return {"name": name, "values": [
        {"key": k, "value": v, "enabled": True,
         **({"type": "secret"} if k in ("password", "token") else {})} for k, v in values.items()]}


def main(swagger, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    spec = json.loads(Path(swagger).read_text())
    (out / "example-service.postman_collection.json").write_text(json.dumps(collection(spec), indent=1))
    for name, (base, tok) in ENVS.items():
        (out / f"{name}.postman_environment.json").write_text(
            json.dumps(environment(name, base, tok), indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:3])
