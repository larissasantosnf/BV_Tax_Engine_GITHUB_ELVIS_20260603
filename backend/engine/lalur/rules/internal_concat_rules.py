from __future__ import annotations

import re


class InternalConcatRules:
    family = "internal_concat"

    @staticmethod
    def is_supported(formula: str, dependencies: list[str]) -> bool:
        if dependencies:
            return False
        text = str(formula or "").upper().replace(" ", "")
        if "!" in text:
            return False
        return re.fullmatch(r"=\$?[A-Z]{1,3}\$?\d+&\"-(IRPJ|CSLL)\"", text) is not None
