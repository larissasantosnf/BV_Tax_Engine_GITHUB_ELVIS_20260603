from engines.partial_formula_engine import PartialFormulaSheetEngine


class Engine(PartialFormulaSheetEngine):
    status = "CONT_ENGINE_DIAGNOSED"
    partial_status = "CONT_PARTIAL_ENGINE_VALIDATED"
    diagnostic_status = "CONT_ENGINE_DIAGNOSED"
    not_treatment_message = "CONT nao esta liberada como destino de tratamento; a sheet se atualiza por formulas."
