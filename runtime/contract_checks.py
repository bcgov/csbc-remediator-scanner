"""The runtime fault and the plain-text, id and integer checks every boundary uses."""

import re


ID = re.compile(r"[a-f0-9]{32}\Z")


class RuntimeFault(ValueError):
    def __init__(self, message, code="runtime_blocked"):
        super().__init__(message)
        self.code = code


def object_only(value, required, optional=()):
    if not isinstance(value, dict) or set(value) - set(required) - set(optional):
        raise RuntimeFault("Unexpected request fields.", "invalid_request")
    if set(required) - set(value):
        raise RuntimeFault("Required request fields are missing.", "invalid_request")
    return value


def text(value, label, maximum=240):
    if (not isinstance(value, str) or not 1 <= len(value.strip()) <= maximum
            or any(ord(char) < 32 or ord(char) == 127
                   or 0xD800 <= ord(char) <= 0xDFFF for char in value)):
        raise RuntimeFault(f"{label} must contain 1-{maximum} plain-text characters.",
                           "invalid_request")
    # Reject sensitive-looking input rather than store it in another source of truth.
    result = value.strip()
    if (re.search(r"(?i)(?:https?://|bearer\s|-----BEGIN|"
                  r"\b(?:password|secret|token|api[_-]?key)\s*[:=])", result)
            or re.search(r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b", result)):
        raise RuntimeFault(f"{label} must not contain URLs, credentials, or personal data.",
                           "sensitive_input")
    return result


def identifier(value):
    if not isinstance(value, str) or not ID.fullmatch(value):
        raise RuntimeFault("Invalid record ID.", "invalid_request")
    return value


def integer(value, label, minimum, maximum):
    if type(value) is not int or not minimum <= value <= maximum:
        raise RuntimeFault(f"{label} must be an integer from {minimum} to {maximum}.",
                           "invalid_request")
    return value
