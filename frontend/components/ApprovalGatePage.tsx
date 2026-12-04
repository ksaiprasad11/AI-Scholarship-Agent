"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  AlertTriangle,
  CheckCircle2,
  Loader2,
  ShieldAlert,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Separator } from "@/components/ui/separator";
import { Skeleton } from "@/components/ui/skeleton";
import { FormPreview } from "@/components/FormPreview";
import type { FieldMapping } from "@/components/FormPreview";
import { approveRun, cancelRun, getRun } from "@/lib/api";
import type { AgentRun } from "@/lib/types";
import { toast } from "sonner";

export function ApprovalGatePage({ runId }: { runId: string }) {
  const router = useRouter();
  const [run, setRun] = useState<AgentRun | null>(null);
  const [loading, setLoading] = useState(true);
  const [approving, setApproving] = useState(false);
  const [cancelling, setCancelling] = useState(false);

  useEffect(() => {
    getRun(runId)
      .then(setRun)
      .catch((e) => toast.error((e as Error).message))
      .finally(() => setLoading(false));
  }, [runId]);

  // Derive field mappings from the last FILLING step detail
  const fieldMappings: FieldMapping[] = (() => {
    if (!run) return [];
    const fillStep = [...run.steps]
      .reverse()
      .find((s) => s.step_name === "fill" || s.step_name === "form_filled");
    if (!fillStep?.detail) return [];
    const detail = fillStep.detail as { field_mappings?: FieldMapping[] };
    return detail.field_mappings ?? [];
  })();

  async function handleApprove() {
    setApproving(true);
    try {
      await approveRun(runId);
      toast.success("Application submitted!");
      router.push(`/runs/${runId}`);
    } catch (e) {
      toast.error((e as Error).message);
      setApproving(false);
    }
  }

  async function handleCancel() {
    setCancelling(true);
    try {
      await cancelRun(runId);
      toast.info("Application cancelled.");
      router.push("/scholarships");
    } catch (e) {
      toast.error((e as Error).message);
      setCancelling(false);
    }
  }

  if (loading) return <Skeleton className="h-80 w-full max-w-2xl mx-auto" />;
  if (!run) return null;

  if (run.status !== "AWAITING_APPROVAL") {
    return (
      <div className="mx-auto max-w-2xl">
        <Card>
          <CardContent className="flex flex-col items-center gap-3 py-12 text-center">
            <AlertTriangle className="h-10 w-10 text-amber-500" />
            <p className="font-medium">This run is not awaiting approval.</p>
            <p className="text-sm text-muted-foreground">
              Current status: <strong>{run.status}</strong>
            </p>
            <Button variant="outline" onClick={() => router.push(`/runs/${runId}`)}>
              Back to Run
            </Button>
          </CardContent>
        </Card>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      {/* Safety banner */}
      <div className="flex items-start gap-3 rounded-lg border border-amber-300 bg-amber-50 dark:bg-amber-950/20 dark:border-amber-700 p-4">
        <ShieldAlert className="h-5 w-5 text-amber-600 dark:text-amber-400 mt-0.5 shrink-0" />
        <div className="text-sm text-amber-800 dark:text-amber-300">
          <strong>Review before submitting.</strong> The agent will submit this
          application on your behalf only after you click{" "}
          <strong>Approve and Submit</strong>. This action cannot be undone.
        </div>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Application Review</CardTitle>
          <p className="text-sm text-muted-foreground">
            Verify the information below before approving.
          </p>
        </CardHeader>

        <CardContent className="space-y-4">
          {fieldMappings.length > 0 ? (
            <FormPreview fields={fieldMappings} />
          ) : (
            <p className="text-sm text-muted-foreground italic">
              Detailed field mappings will appear here once the agent finishes
              filling the form.
            </p>
          )}

          <Separator />

          <div className="flex items-center gap-3 pt-2">
            <Button onClick={handleApprove} disabled={approving || cancelling}>
              {approving ? (
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
              ) : (
                <CheckCircle2 className="mr-2 h-4 w-4" />
              )}
              Approve and Submit
            </Button>
            <Button
              variant="outline"
              onClick={handleCancel}
              disabled={approving || cancelling}
            >
              {cancelling && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
              Cancel
            </Button>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
