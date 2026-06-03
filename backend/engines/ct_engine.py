from engines.partial_formula_engine import PartialFormulaSheetEngine


class Engine(PartialFormulaSheetEngine):
    status = "CT_VIEWER_VALIDATOR_CLASSIFIED"
    partial_status = "CT_PARTIAL_ENGINE_VALIDATED"
    diagnostic_status = "CT_ENGINE_DIAGNOSED"
    not_treatment_message = "CT nao esta liberada como destino de tratamento nesta fase."
