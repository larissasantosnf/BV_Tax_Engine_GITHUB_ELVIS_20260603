from engines.partial_formula_engine import PartialFormulaSheetEngine


class Engine(PartialFormulaSheetEngine):
    status = "OFD_VIEWER_VALIDATOR_CLASSIFIED"
    partial_status = "OFD_PARTIAL_ENGINE_VALIDATED"
    diagnostic_status = "OFD_ENGINE_DIAGNOSED"
    not_treatment_message = "OFD nao esta liberada como destino de tratamento nesta fase."
