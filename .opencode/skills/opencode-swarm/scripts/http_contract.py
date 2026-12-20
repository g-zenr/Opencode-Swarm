"""Validate a captured HTTP response without opening connections or printing its contents."""
import json
import math
import re


def unique_object(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("duplicate JSON field")
    return data


def matches(value, expected):
    if type(value) is not type(expected):
        return False
    if isinstance(value, dict):
        return value.keys() == expected.keys() and all(matches(value[k], expected[k]) for k in value)
    if isinstance(value, list):
        return len(value) == len(expected) and all(matches(a, b) for a, b in zip(value, expected))
    return value == expected and (not isinstance(value, float) or math.isfinite(value))


def verify_response(expected, status, headers, body):
    """Check status, required headers and an exact UTF-8 JSON or text response."""
    if not isinstance(expected, dict) or set(expected) not in ({"status", "headers", "json"},
                                                             {"status", "headers", "text"}):
        raise ValueError("expected status, headers and exactly one payload")
    if "text" in expected and not isinstance(expected["text"], str):
        raise ValueError("expected a text response")
    if type(expected["status"]) is not int or not 100 <= expected["status"] <= 599:
        raise ValueError("invalid expected status")
    if not isinstance(status, int) or status != expected["status"]:
        raise ValueError("HTTP status mismatch")
    required = expected["headers"]
    if not isinstance(required, dict) or not required:
        raise ValueError("missing expected headers")
    names = set()
    for key, value in required.items():
        if (not isinstance(key, str) or not re.fullmatch(r"[a-zA-Z0-9-]+", key) or key.lower() in names
                or not isinstance(value, str) or not value.strip()):
            raise ValueError("invalid header contract")
        names.add(key.lower())
        values = [v.strip() for k, v in headers.items() if k.lower() == key.lower()]
        if values != [value]:
            raise ValueError("HTTP header mismatch")
    if "content-type" not in names:
        raise ValueError("missing content type")
    try:
        data = body.decode("utf-8")
        if "json" in expected:
            data = json.loads(data, object_pairs_hook=unique_object)
    except ValueError:
        raise ValueError("invalid response encoding or JSON") from None
    if not matches(data, expected.get("json", expected.get("text"))):
        raise ValueError("response body mismatch")
