"""Flag deny list matching for argv lists.

Two checks use the same rules:

* The catalog check refuses a template whose fixed tokens match a deny entry.
* The final check refuses an argv that holds a deny entry in any form.

Forms covered: the exact flag, the `--flag=value` form, a glob entry such as
`--script=*` or `--auth_*`, an attached short value such as `-D1.2.3.4`, and
a combined short cluster such as `-sSV` or `-vA`. Tokens that are fixed
template literals are exempt from the prefix and cluster rules (the catalog
vetted them), but never from the exact, `=` and glob rules.
"""

from __future__ import annotations

from fnmatch import fnmatchcase
import re

_SINGLE_DASH_LETTERS = re.compile(r"^-[A-Za-z]{2,}$")


def _split_flag(token):
    name, sep, _value = token.partition("=")
    return name if sep else token


def _glob(entry):
    return any(c in entry for c in "*?[")


def matches_deny(token, deny_list, *, template_literal=False):
    """Return the matching deny entry or None."""
    if not isinstance(token, str) or not token.startswith("-"):
        return None
    name = _split_flag(token)
    for entry in deny_list:
        if entry == "*":
            return entry
        if _glob(entry):
            if fnmatchcase(token, entry) or fnmatchcase(name, entry):
                return entry
            continue
        if token == entry or name == entry:
            return entry
    if template_literal:
        return None
    for entry in deny_list:
        if _glob(entry) or not entry.startswith("-") or entry.startswith("--"):
            continue
        if token.startswith(entry):
            return entry
        if len(entry) == 2 and _SINGLE_DASH_LETTERS.match(token) and entry[1] in token[1:]:
            return entry
    return None


def first_denied(argv, deny_list, literals=()):
    """Return (index, entry) for the first denied token, else None."""
    literal_set = set(literals)
    for index, token in enumerate(argv):
        entry = matches_deny(token, deny_list, template_literal=token in literal_set)
        if entry is not None:
            return index, entry
    return None
