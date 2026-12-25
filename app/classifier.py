"""Deterministic local routing shared by the API and offline evaluation."""

import re

BASELINE = "1.0.0"
CANDIDATE = "1.1.0-rc.1"

# First matching category wins, in priority order. Match whole words only.
_RULES = {
    "account_access": (
        "password", "passcode", "login", "log in", "sign in", "signin",
        "locked", "unlock", "account access", "access my account",
        "account suspended", "reset link", "two factor", "2fa",
    ),
    "billing": (
        "bill", "billing", "invoice", "refund", "payment", "charge",
        "charged", "charged twice", "overcharged", "subscription", "credit card",
    ),
    "shipping": (
        "shipping", "shipment", "shipped", "delivery", "delivered", "deliver",
        "tracking", "track", "package", "parcel", "order", "courier",
    ),
    "technical_support": (
        "error", "bug", "crash", "crashes", "not working", "slow", "timeout",
    ),
}


def validate_version(version: str) -> None:
    if version not in (BASELINE, CANDIDATE):
        raise ValueError(f"Unknown model version: {version!r}")


def predict(text: str, model_version: str = BASELINE) -> str:
    """Route by priority, falling back to technical support for unmatched text."""
    validate_version(model_version)
    # Normalize punctuation so sign-in, SIGN IN and sign/in match alike.
    ticket = " " + " ".join(re.findall(r"[^\W_]+", text.casefold())) + " "
    for label, terms in _RULES.items():
        if any(f" {term} " in ticket for term in terms):
            # Controlled regression: the candidate has no account access queue.
            # Redirect its tickets even when a lower-priority rule also matches.
            if model_version == CANDIDATE and label == "account_access":
                return "technical_support"
            return label
    return "technical_support"
