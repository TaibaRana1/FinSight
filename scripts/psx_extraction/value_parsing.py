"""Parse reported financial values, units, and missing/zero semantics."""
from __future__ import annotations

import re
from dataclasses import dataclass


NUM_TOKEN = re.compile(
    r"^\(?-?\d{1,3}(?:,\d{3})*(?:\.\d+)?\)?%?$|^-$|^–$|^—$|^\($|^\)$"
)
VALUE_RE = re.compile(
    r"(\(\s*-?\d{1,3}(?:,\d{3})*(?:\.\d+)?\s*\)|-?\d{1,3}(?:,\d{3})*(?:\.\d+)?|-|–|—)"
)


@dataclass
class ParsedValue:
    original_value_text: str
    original_value_numeric: float | None
    value_sign_convention: str
    is_missing: str
    is_zero: str


# Apostrophe variants in PSX statement headers (ASCII, U+2019, U+2018).
_QUOTE = r"['’‘]"


def detect_unit(text: str) -> tuple[str, int | None, str]:
    """Return (unit, scale_factor, currency).

    Recognizes thousand-PKR headers including typographic quotes such as
    ``(Rupees ‘000)`` and ``(PKR in ‘000’)``. Does not treat bare ``000``
    tokens outside a rupee/PKR/Rs unit phrase as denomination markers.
    """
    low = text.lower()
    # Thousand: currency word + optional "in" + quoted 000 (any common quote)
    if re.search(
        rf"(?:rupees?|rs\.?|pkr)\s+in\s*{_QUOTE}?000{_QUOTE}?\b|"
        rf"in\s*{_QUOTE}000{_QUOTE}?|"
        rf"\((?:rupees?|rs\.?|pkr)\s*(?:in\s*)?{_QUOTE}000{_QUOTE}?\)|"
        rf"(?:rupees?|rs\.?|pkr)\s*{_QUOTE}000{_QUOTE}?",
        low,
    ):
        return "thousand", 1000, "PKR"
    if re.search(r"(?:rupees?|rs\.?|pkr)\s+in\s+thousand", low):
        return "thousand", 1000, "PKR"
    if re.search(r"(?:rupees?|rs\.?|pkr)\s+in\s+million", low):
        return "million", 1_000_000, "PKR"
    if re.search(r"(?:rupees?|rs\.?|pkr)\s+in\s+billion", low):
        return "billion", 1_000_000_000, "PKR"
    # KOHC-style faces print bare "Rupees" column headers for absolute amounts
    if re.search(r"(?m)^\s*rupees\s*$", text, re.I) or re.search(
        r"\bnote\s+rupees\s+rupees\b", low
    ):
        return "absolute", 1, "PKR"
    if re.search(r"\b(pkr|rupees|rs\.?)\b", low):
        return "unknown", None, "PKR"
    return "unknown", None, "unknown"


def parse_value_token(token: str) -> ParsedValue:
    raw = token.strip()
    if raw in {"", "-", "–", "—", "—"}:
        return ParsedValue(raw or "-", None, "unknown", "yes", "no")
    # Parentheses negative
    if raw.startswith("(") and raw.endswith(")"):
        inner = raw[1:-1].replace(",", "").strip()
        try:
            num = -float(inner)
        except ValueError:
            return ParsedValue(raw, None, "parentheses_negative", "yes", "no")
        return ParsedValue(
            raw,
            num,
            "parentheses_negative",
            "no",
            "yes" if abs(num) < 1e-12 else "no",
        )
    cleaned = raw.replace(",", "")
    try:
        num = float(cleaned)
    except ValueError:
        return ParsedValue(raw, None, "unknown", "yes", "no")
    return ParsedValue(
        raw,
        num,
        "as_reported",
        "no",
        "yes" if abs(num) < 1e-12 else "no",
    )


def extract_trailing_values(line: str, max_values: int = 2) -> tuple[str, list[str]]:
    """
    Split a statement line into label and trailing numeric tokens.
    Handles optional note numbers before values.
    """
    # Keep original spacing lightly normalized
    s = re.sub(r"[ \t]+", " ", line).strip()
    if not s:
        return "", []

    # Tokenize
    tokens = s.split(" ")
    values: list[str] = []
    cut = len(tokens)

    # Walk backwards collecting value-like tokens, skipping lone note ints
    i = len(tokens) - 1
    while i >= 0 and len(values) < max_values:
        tok = tokens[i]
        # Skip standalone note references that are small integers without commas
        # when previous tokens suggest values already, handled below.
        if VALUE_RE.fullmatch(tok) or tok in {"-", "–", "—"}:
            # Prefer accounting amounts (commas or parentheses or large)
            values.insert(0, tok)
            cut = i
            i -= 1
            continue
        break

    # If we captured a small note number as first "value", drop it when we have >2 nums.
    # Re-parse more carefully: find all value tokens at end, allowing optional note int.
    # Example: "Revenue ... 27 71,892,837 66,038,689"
    end_vals: list[str] = []
    j = len(tokens) - 1
    while j >= 0 and len(end_vals) < max_values + 1:
        tok = tokens[j]
        if VALUE_RE.fullmatch(tok) or tok in {"-", "–", "—"}:
            end_vals.insert(0, tok)
            j -= 1
            continue
        break

    if len(end_vals) >= 2:
        # Strip a leading note reference (1–3 digit int) when following token(s) look like amounts.
        first = end_vals[0]
        rest_looks_amount = any(
            ("," in t) or t.startswith("(") or t in {"-", "–", "—"} or (re.fullmatch(r"\d{4,}", t.replace(",", "")) is not None)
            for t in end_vals[1:]
        )
        if (
            re.fullmatch(r"\d{1,3}", first)
            and "," not in first
            and not first.startswith("(")
            and rest_looks_amount
        ):
            end_vals = end_vals[1:]
        values = end_vals[:max_values]
        # Recompute cut index
        joined = " ".join(tokens)
        # Find cut by removing trailing value tokens from end
        cut = len(tokens)
        remaining = list(values)
        k = len(tokens) - 1
        while k >= 0 and remaining:
            if tokens[k] == remaining[-1] or (
                remaining[-1] in {"-", "–", "—"} and tokens[k] in {"-", "–", "—"}
            ):
                remaining.pop()
                cut = k
            k -= 1
        # Also drop optional note immediately before values
        if cut > 0 and re.fullmatch(r"\d{1,3}", tokens[cut - 1]):
            # only if the next token (first value) has commas or parentheses or is large
            if values and ("," in values[0] or values[0].startswith("(") or values[0] in {"-", "–", "—"}):
                cut -= 1
        label = " ".join(tokens[:cut]).strip(" -:")
        return label, values

    if len(end_vals) == 1:
        values = end_vals
        cut = len(tokens) - 1
        if cut > 0 and re.fullmatch(r"\d{1,3}", tokens[cut - 1]) and ("," in values[0] or values[0].startswith("(")):
            cut -= 1
        label = " ".join(tokens[:cut]).strip(" -:")
        return label, values

    return s, []
