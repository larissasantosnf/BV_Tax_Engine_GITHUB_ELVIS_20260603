import { createFileRoute } from "@tanstack/react-router";
import { RealSheetGate } from "@/components/bv/RealSheetView";
import { LalurRealView } from "@/components/bv/views/LalurRealView";

function LalurReal() {
  return (
    <RealSheetGate
      name="LALUR"
      render={(payload) => <LalurRealView payload={payload} />}
    />
  );
}

export const Route = createFileRoute("/sheets/lalur")({
  head: () => ({ meta: [{ title: "LALUR — BV Tax Engine" }] }),
  component: LalurReal,
});
