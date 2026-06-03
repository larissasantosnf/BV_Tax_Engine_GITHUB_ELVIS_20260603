from __future__ import annotations

import re


class InternalRoundRules:
    family = "internal_round"

    @classmethod
    def is_supported(cls, formula: str, dependencies: list[str]) -> bool:
        if dependencies:
            return False
        text = str(formula or "").upper().replace(" ", "")
        if "!" in text or ":" in text:
            return False
        if any(token in text for token in ("IF(", "SUM(", "SUMIF(", "VLOOKUP(", "INDIRECT(", "EOMONTH(", "&")):
            return False
        return cls._matches_round_arithmetic(text)

    @staticmethod
    def _matches_round_arithmetic(text: str) -> bool:
        text = text[1:] if text.startswith("=") else text
        if text.startswith("-"):
            text = text[1:]
        match = re.fullmatch(r"ROUND\((.+),(-?\d+)\)", text)
        if not match:
            return False
        expression = match.group(1)
        reduced = re.sub(r"\$?[A-Z]{1,3}\$?\d+", "CELL", expression)
        reduced = re.sub(r"\d+(?:[\.,]\d+)?", "NUM", reduced)
        return re.fullmatch(r"[A-Z0-9_,+\-*/().]+", reduced) is not None
