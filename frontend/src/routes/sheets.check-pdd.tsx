import { createFileRoute } from "@tanstack/react-router";
import { RealSheetGate } from "@/components/bv/RealSheetView";
import { CheckPddRealView } from "@/components/bv/views/CheckPddRealView";

function CheckPddSheet() {
  return (
    <RealSheetGate
      name="Check PDD"
      render={(payload) => <CheckPddRealView payload={payload} />}
    />
  );
}

export const Route = createFileRoute("/sheets/check-pdd")({
  head: () => ({ meta: [{ title: "Check PDD — BV Tax Engine" }] }),
  component: CheckPddSheet,
});
