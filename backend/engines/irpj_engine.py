from engines.partial_formula_engine import PartialFormulaSheetEngine


class Engine(PartialFormulaSheetEngine):
    status = "IRPJ_VIEWER_INPUT_CLASSIFIED"
    partial_status = "IRPJ_PARTIAL_ENGINE_VALIDATED"
    diagnostic_status = "IRPJ_ENGINE_DIAGNOSED"
    not_treatment_message = "IRPJ nao esta liberada como destino de tratamento nesta fase."
