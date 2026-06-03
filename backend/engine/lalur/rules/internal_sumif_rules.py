from __future__ import annotations

import re


class InternalSumifRules:
    family = "internal_sumif"

    @classmethod
    def is_supported(cls, formula: str, dependencies: list[str]) -> bool:
        if dependencies:
            return False
        text = str(formula or "").upper().replace(" ", "")
        if "SUMIF(" not in text:
            return False
        if "!" in text and not re.search(r"\bLALUR!", text):
            return False
        return cls._has_safe_sumif_shape(text)

    @staticmethod
    def _has_safe_sumif_shape(text: str) -> bool:
        cell = r"\$?[A-Z]{1,3}\$?\d+"
        range_ref = rf"(?:LALUR!)?{cell}:{cell}"
        criteria = rf'(?:"[<>]?=?-?\d+(?:[\.,]\d+)?"|{cell}|(?:LALUR!){cell})'
        sumif = rf"SUMIF\({range_ref},{criteria},{range_ref}\)"
        return (
            re.fullmatch(rf"={sumif}", text) is not None
            or re.fullmatch(rf"=ROUND\({sumif},-?\d+\)", text) is not None
        )
