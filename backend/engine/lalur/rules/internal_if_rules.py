from __future__ import annotations

import re


class InternalIfRules:
    family = "internal_if"

    @classmethod
    def is_supported(cls, formula: str, dependencies: list[str]) -> bool:
        if dependencies:
            return False
        text = str(formula or "").upper().replace(" ", "")
        if "!" in text or ":" in text:
            return False
        return any(pattern.fullmatch(text) for pattern in cls._patterns())

    @staticmethod
    def _patterns() -> list[re.Pattern[str]]:
        cell = r"\$?[A-Z]{1,3}\$?\d+"
        num = r"-?\d+(?:[\.,]\d+)?"
        return [
            re.compile(rf"=IF\({cell}<({num}),({num}|{cell}),({num}|{cell})\)"),
            re.compile(rf"=IF\({cell}={cell},\"VERDADEIRO\",\"FALSO\"\)"),
            re.compile(rf"=ROUND\(IF\({cell}=\"SIM\",{cell}\*{cell},{num}\),-?\d+\)"),
        ]
