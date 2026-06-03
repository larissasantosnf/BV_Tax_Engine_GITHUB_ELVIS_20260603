from engines.partial_formula_engine import PartialFormulaSheetEngine


class Engine(PartialFormulaSheetEngine):
    status = "CSLL_VIEWER_INPUT_CLASSIFIED"
    partial_status = "CSLL_PARTIAL_ENGINE_VALIDATED"
    diagnostic_status = "CSLL_ENGINE_DIAGNOSED"
    not_treatment_message = "CSLL nao esta liberada como destino de tratamento nesta fase."
