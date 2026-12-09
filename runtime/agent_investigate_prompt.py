"""Prompt text that makes the planner investigate on its own, beyond the tool alerts."""


def text():
    return ("Look beyond the tool signals. Combine evidence from different tools (ports, versions, headers, "
            "discovered routes such as /robots.txt or /api/.../meta). When something looks suspicious, form your "
            "own hypothesis and investigate it (own path / own probe), then send it to Garage like any other "
            "hypothesis. Before you finish, once every tool signal went to Garage, send at least one hypothesis of "
            "your own from combined evidence (for example the service/proxy and version nmap reported plus a "
            "route or header ZAP found: information disclosure, exposed meta/robots content, a leaked version). Say what you combined and why: for a hypothesis you formed yourself (not copied from a "
            'tool alert) add to its verify_candidate "tags" the fields "origin":"agent-found" and '
            '"based_on":"<tools/evidence combined and why, max 300 chars>"; leave both out for a tool alert.\n')
