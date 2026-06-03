from engines.partial_formula_engine import PartialFormulaSheetEngine


class Engine(PartialFormulaSheetEngine):
    status = "VC1_ENGINE_DIAGNOSED"
    partial_status = "VC1_PARTIAL_ENGINE_VALIDATED"
    diagnostic_status = "VC1_ENGINE_DIAGNOSED"
    not_treatment_message = (
        "VC1 nao esta liberada como destino de tratamento; "
        "a sheet calcula variacao cambial por formulas e preserva PTAX/input vivo."
    )
