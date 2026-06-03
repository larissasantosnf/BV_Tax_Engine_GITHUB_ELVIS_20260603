import { createFileRoute } from "@tanstack/react-router";
import { RealSheetGate } from "@/components/bv/RealSheetView";
import { LeadRealView } from "@/components/bv/views/LeadRealView";

function LeadReal() {
  return (
    <RealSheetGate
      name="LEAD"
      render={(payload) => <LeadRealView payload={payload} />}
    />
  );
}

export const Route = createFileRoute("/sheets/lead")({
  head: () => ({ meta: [{ title: "LEAD — BV Tax Engine" }] }),
  component: LeadReal,
});
