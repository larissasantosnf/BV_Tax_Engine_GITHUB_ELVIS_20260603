from __future__ import annotations

import re
from dataclasses import dataclass

from engine.lalur.lalur_dependencies import detect_dependencies
from engine.lalur.lalur_formula_catalog import FormulaRecord
from engine.lalur.rules.conditional_rules import ConditionalRules
from engine.lalur.rules.internal_concat_rules import InternalConcatRules
from engine.lalur.rules.internal_date_rules import InternalDateRules
from engine.lalur.rules.internal_eomonth_rules import InternalEomonthRules
from engine.lalur.rules.internal_if_rules import InternalIfRules
from engine.lalur.rules.internal_round_rules import InternalRoundRules
from engine.lalur.rules.internal_sumif_rules import InternalSumifRules
from engine.lalur.rules.internal_sum_rules import InternalSumRules


ALLOWED_SEMESTER_DEPENDENCIES = {"SEMESTRE01", "SEMESTRE02"}


@dataclass(frozen=True)
class RuleDecision:
    calculable: bool
    reason: str = ""
    category: str = "classification_only"


class DependencyRules:
    @classmethod
    def decide(cls, record: FormulaRecord) -> RuleDecision:
        dependencies = detect_dependencies(record.formula)
        external = [dep for dep in dependencies if dep not in ALLOWED_SEMESTER_DEPENDENCIES]
        if external:
            return RuleDecision(
                False,
                "Dependência externa ainda não migrada para motor próprio: " + ", ".join(external),
                "external_dependency",
            )

        family = record.family
        if family == "parametros_periodo":
            return RuleDecision(True, category="safe_period")
        if family in {"busca_semestre_01", "busca_semestre_02", "busca_semestre_dinamica"}:
            return cls._semester_lookup_decision(record.formula)
        if family == "soma_subtotal" and InternalSumRules.is_supported(record.formula, dependencies):
            return RuleDecision(True, category="safe_internal_sum")
        if family == "soma_condicional" and InternalSumifRules.is_supported(record.formula, dependencies):
            return RuleDecision(True, category="safe_internal_sumif")
        if family == "condicional" and ConditionalRules.is_supported(record.formula, dependencies):
            return RuleDecision(True, category="safe_conditional")
        if family == "condicional" and InternalIfRules.is_supported(record.formula, dependencies):
            return RuleDecision(True, category="safe_internal_if")
        if family == "outra_formula" and InternalRoundRules.is_supported(record.formula, dependencies):
            return RuleDecision(True, category="safe_internal_round")
        if family == "outra_formula" and InternalConcatRules.is_supported(record.formula, dependencies):
            return RuleDecision(True, category="safe_internal_concat")
        if family == "outra_formula" and InternalEomonthRules.is_supported(record.formula, dependencies):
            return RuleDecision(True, category="safe_internal_eomonth")
        if family == "outra_formula" and InternalDateRules.is_supported(record.formula, dependencies):
            return RuleDecision(True, category="safe_internal_date")

        return RuleDecision(False, "Família/fórmula classificada, mas ainda sem cálculo Python validado.", "unknown")

    @staticmethod
    def _semester_lookup_decision(formula: str) -> RuleDecision:
        text = str(formula or "").upper()
        if "VLOOKUP" not in text:
            return RuleDecision(False, "Busca de semestre sem VLOOKUP reconhecido.", "unknown")
        if not re.search(r"\bSEMESTRE0[12]\b|INDIRECT\(.+SEMESTRE|'0[12]'!", text):
            return RuleDecision(False, "Range de semestre não reconhecido para busca segura.", "unknown")
        return RuleDecision(True, category="safe_semester_lookup")
