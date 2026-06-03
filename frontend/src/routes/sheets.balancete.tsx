import { createFileRoute } from "@tanstack/react-router";
import { withRealSheet } from "@/components/bv/RealSheetView";
import { GenericSheetView } from "@/components/bv/GenericSheetView";

function BalanceteLegacy() {
  return (
    <GenericSheetView
      title="Balancete"
      subtitle="Balancete consolidado do período"
      sectionTitle="BALANCETE"
    />
  );
}

export const Route = createFileRoute("/sheets/balancete")({
  head: () => ({ meta: [{ title: "Balancete — BV Tax Engine" }] }),
  component: withRealSheet("01", BalanceteLegacy, { technical: true }),
});
