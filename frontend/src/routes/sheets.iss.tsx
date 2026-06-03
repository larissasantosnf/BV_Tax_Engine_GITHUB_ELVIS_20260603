import { createFileRoute } from "@tanstack/react-router";
import { RealSheetGate } from "@/components/bv/RealSheetView";
import { IssRealView } from "@/components/bv/views/IssRealView";

export const Route = createFileRoute("/sheets/iss")({
  head: () => ({ meta: [{ title: "ISS — BV Tax Engine" }] }),
  component: IssReal,
});

function IssReal() {
  return (
    <RealSheetGate
      name="ISS"
      render={(payload) => <IssRealView payload={payload} />}
    />
  );
}
