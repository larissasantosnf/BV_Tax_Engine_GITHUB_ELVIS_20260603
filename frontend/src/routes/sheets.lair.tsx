import { createFileRoute } from "@tanstack/react-router";
import { RealSheetGate } from "@/components/bv/RealSheetView";
import { LairRealView } from "@/components/bv/views/LairRealView";

function LairReal() {
  return (
    <RealSheetGate
      name="LAIR"
      render={(payload) => <LairRealView payload={payload} />}
    />
  );
}

export const Route = createFileRoute("/sheets/lair")({
  head: () => ({ meta: [{ title: "LAIR — BV Tax Engine" }] }),
  component: LairReal,
});
