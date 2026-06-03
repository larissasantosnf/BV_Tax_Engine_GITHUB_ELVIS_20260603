from engines.partial_formula_engine import PartialFormulaSheetEngine


class Engine(PartialFormulaSheetEngine):
    status = "EST_IRCS_ENGINE_DIAGNOSED"
    partial_status = "EST_IRCS_PARTIAL_ENGINE_VALIDATED"
    diagnostic_status = "EST_IRCS_ENGINE_DIAGNOSED"
    not_treatment_message = (
        "EST-IRCS nao esta liberada para insercao automatica nesta fase; "
        "ajuste novo exige regra de negocio futura."
    )
