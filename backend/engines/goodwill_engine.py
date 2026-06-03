from engines.partial_formula_engine import PartialFormulaSheetEngine


class Engine(PartialFormulaSheetEngine):
    status = "GOODWILL_ENGINE_DIAGNOSED"
    partial_status = "GOODWILL_PARTIAL_ENGINE_VALIDATED"
    diagnostic_status = "GOODWILL_ENGINE_DIAGNOSED"
    not_treatment_message = "Goodwill nao esta liberada para insercao automatica nesta fase; operacao nova permanece manual/futura."
