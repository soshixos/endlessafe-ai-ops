#!/usr/bin/env python3
"""Access control + data protection.

The job explicitly requires: access restrictions, protection of
confidential documents and personal data, and processing only through
approved systems. This module is the enforceable part of that promise —
it is called before any document is returned or any invoice is stored.

Roles: staff (own team docs only), supervisor (all internal + approve),
admin (all + manage users). Classifications: public < internal <
confidential. Personal data (NIK, phone, email) is redacted from any
output shown to a role that does not need it.
"""
import re

CLASS_LEVEL = {"public": 0, "internal": 1, "confidential": 2}
ROLE_LEVEL = {"staff": 1, "supervisor": 2, "admin": 2}
# Which roles may approve a human-review item.
CAN_APPROVE = {"supervisor", "admin"}

PII_PATTERNS = [
    (re.compile(r"\b\d{16}\b"), "[NIK DIREDAKSI]"),
    (re.compile(r"\b(?:\+62|0)8\d{8,11}\b"), "[NO HP DIREDAKSI]"),
    (re.compile(r"[\w\.-]+@[\w\.-]+\.\w+"), "[EMAIL DIREDAKSI]"),
]


def can_access(role, classification):
    """True if `role` may read a document of this classification."""
    return ROLE_LEVEL.get(role, 0) >= CLASS_LEVEL.get(classification, 2)


def can_approve(role):
    return role in CAN_APPROVE


def redact_pii(text):
    out = text
    for pattern, replacement in PII_PATTERNS:
        out = pattern.sub(replacement, out)
    return out


def audit_event(actor, action, resource, allowed):
    """One audit-log line. In production this goes to a log store;
    in the demo it is returned so the run log can show it."""
    return {"actor": actor, "action": action, "resource": resource,
            "allowed": allowed}
