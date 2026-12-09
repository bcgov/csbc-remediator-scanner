"""Strict JSON for the runtime: no duplicate keys, no NaN or Infinity."""

import json

from .contract_checks import RuntimeFault


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise RuntimeFault("Duplicate JSON fields are not permitted.", "invalid_request")
        result[key] = value
    return result


def _invalid_constant(_):
    raise RuntimeFault("Non-finite JSON numbers are not permitted.", "invalid_request")


# Strict decoder: no duplicate keys, no NaN or Infinity.
STRICT = json.JSONDecoder(object_pairs_hook=_unique_object, parse_constant=_invalid_constant)


def decode_json(raw):
    try:
        return STRICT.decode(raw)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as error:
        raise RuntimeFault("Invalid JSON.", "invalid_request") from error


def encode_json(value):
    return json.dumps(value, ensure_ascii=True, allow_nan=False, separators=(",", ":"))
