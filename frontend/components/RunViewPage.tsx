"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import {
  ArrowLeft,
  CheckCircle2,
  Clock,
  Loader2,
  XCircle,
  AlertCircle,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { LinkButton } from "@/components/ui/link-button";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { ActivityFeed } from "@/components/ActivityFeed";
import { AgentRunNav, type RunTab } from "@/components/AgentRunNav";
import { AgentAuditLog, type AuditEntry } from "@/components/AgentAuditLog";
import { AgentReport, type AgentMetrics } from "@/components/AgentReport";
import { createSSEConnection, cancelRun, getRun } from "@/lib/api";
import type { AgentRun, RunStatus, SSEEvent } from "@/lib/types";
import { toast } from "sonner";
import { cn } from "@/lib/utils";

const STATUS_COLOR: Record<RunStatus, string> = {
  CREATED: "bg-muted text-muted-foreground",
  EXPLORING: "bg-blue-100 text-blue-700 dark:bg-blue-900/30 dark:text-blue-300",
  FILLING: "bg-violet-100 text-violet-700 dark:bg-violet-900/30 dark:text-violet-300",
  AWAITING_APPROVAL: "bg-amber-100 text-amber-700 dark:bg-amber-900/30 dark:text-amber-300",
  SUBMITTING: "bg-orange-100 text-orange-700",
  COMPLETED: "bg-green-100 text-green-700 dark:bg-green-900/30 dark:text-green-300",
  FAILED: "bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-300",
  CANCELLED: "bg-muted text-muted-foreground",
  RECOVERING: "bg-yellow-100 text-yellow-700 dark:bg-yellow-900/30 dark:text-yellow-300",
};

const IN_PROGRESS_STATUSES: RunStatus[] = [
  "CREATED", "EXPLORING", "FILLING", "AWAITING_APPROVAL", "SUBMITTING", "RECOVERING"
];

export function RunViewPage({ runId }: { runId: string }) {
  const router = useRouter();
  const [run, setRun] = useState<AgentRun | null>(null);
  const [loading, setLoading] = useState(true);
  const [cancelling, setCancelling] = useState(false);
  const [activeTab, setActiveTab] = useState<RunTab>("activity");
  const cleanupRef = useRef<(() => void) | null>(null);

  // Load initial run state
  useEffect(() => {
    getRun(runId)
      .then(setRun)
      .catch((e) => toast.error((e as Error).message))
      .finally(() => setLoading(false));
  }, [runId]);

  // Connect to SSE stream
  useEffect(() => {
    const cleanup = createSSEConnection(
      runId,
      (event: SSEEvent) => {
        if (event.type === "step") {
          setRun((prev) => {
            if (!prev) return prev;
            const existing = prev.steps.find((s) => s.id === event.id);
            const updatedStep = {
              id: event.id,
              run_id: runId,
              step_name: event.step_name,
              status: event.status,
              detail: event.detail,
              snapshot: null,
              created_at: event.created_at,
            };
            const steps = existing
              ? prev.steps.map((s) => (s.id === event.id ? updatedStep : s))
              : [...prev.steps, updatedStep];
            return { ...prev, steps };
          });
        } else if (
          event.type === "awaiting_approval" ||
          event.type === "completed" ||
          event.type === "failed" ||
          event.type === "cancelled"
        ) {
          getRun(runId).then(setRun).catch(() => null);
        }
      }
    );
    cleanupRef.current = cleanup;
    return () => cleanup();
  }, [runId]);

  async function handleCancel() {
    setCancelling(true);
    try {
      await cancelRun(runId);
      toast.info("Run cancelled.");
      getRun(runId).then(setRun);
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setCancelling(false);
    }
  }

  if (loading) return <Skeleton className="h-80 w-full max-w-4xl mx-auto" />;
  if (!run) return null;

  const isTerminal = ["COMPLETED", "FAILED", "CANCELLED"].includes(run.status);
  const isInProgress = IN_PROGRESS_STATUSES.includes(run.status);
  const awaitingApproval = run.status === "AWAITING_APPROVAL";

  // Convert run steps to audit entries
  const auditEntries: AuditEntry[] = run.steps.map((step) => ({
    id: step.id,
    timestamp: step.created_at,
    level: step.status === "completed" ? "success" : step.status === "failed" ? "error" : "info",
    action: step.step_name,
    details: step.detail,
  }));

  // Build metrics
  const completedSteps = run.steps.filter((s) => s.status === "completed").length;
  const failedSteps = run.steps.filter((s) => s.status === "failed").length;
  const metrics: AgentMetrics = {
    totalSteps: run.steps.length,
    completedSteps,
    failedSteps,
    skippedSteps: 0,
    successRate: run.steps.length > 0 ? Math.round((completedSteps / run.steps.length) * 100) : 0,
    startTime: run.started_at,
    endTime: run.completed_at,
    duration: run.completed_at 
      ? Math.floor((new Date(run.completed_at).getTime() - new Date(run.started_at).getTime()) / 1000)
      : undefined,
    errors: run.error ? [{ step: "agent", error: run.error, recoverable: false }] : [],
    warnings: run.steps.filter((s) => s.status === "failed").map((s) => `${s.step_name}: ${s.detail}`),
  };

  return (
    <div className="space-y-0">
      <div className="mb-6">
        <Button variant="ghost" size="sm" onClick={() => router.back()}>
          <ArrowLeft className="mr-2 h-4 w-4" /> Back
        </Button>
      </div>

      {/* Navigation tabs and status */}
      <AgentRunNav
        activeTab={activeTab}
        onTabChange={setActiveTab}
        runId={runId}
        status={run.status.toLowerCase().replace(/_/g, "_") as any}
        stepCount={run.steps.length}
        successCount={completedSteps}
      />

      {/* Content area */}
      <div className="max-w-4xl mx-auto px-4 py-6">
        {/* Info bar with actions */}
        <div className="flex items-center justify-between mb-6 flex-wrap gap-3">
          <div className="text-sm text-muted-foreground space-y-1">
            <p>Started: {new Date(run.started_at).toLocaleString()}</p>
            {run.completed_at && (
              <p>Completed: {new Date(run.completed_at).toLocaleString()}</p>
            )}
          </div>

          <div className="flex gap-2">
            {awaitingApproval && (
              <LinkButton href={`/runs/${run.id}/review`}>
                Review &amp; Approve
              </LinkButton>
            )}
            {!isTerminal && (
              <Button
                variant="outline"
                size="sm"
                onClick={handleCancel}
                disabled={cancelling}
              >
                {cancelling && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
                Cancel
              </Button>
            )}
          </div>
        </div>

        {/* Error display */}
        {run.error && (
          <div className="flex items-start gap-2 text-destructive text-sm bg-destructive/5 rounded-md p-3 mb-6 border border-destructive/20">
            <AlertCircle className="h-4 w-4 mt-0.5 shrink-0" />
            <span>{run.error}</span>
          </div>
        )}

        {/* Tab content */}
        {activeTab === "activity" && (
          <div className="rounded-lg border border-border bg-card p-4">
            <ActivityFeed steps={run.steps} />
          </div>
        )}

        {activeTab === "audit" && (
          <AgentAuditLog entries={auditEntries} />
        )}

        {activeTab === "report" && (
          <AgentReport metrics={metrics} />
        )}

        {/* Submission evidence */}
        {run.evidence.length > 0 && activeTab === "activity" && (
          <div className="mt-6 rounded-lg border border-green-500/30 bg-green-500/5 p-4">
            <h3 className="text-base font-semibold text-green-600 dark:text-green-400 mb-3">
              Submission Confirmed
            </h3>
            <div className="text-sm space-y-2">
              {run.evidence.map((e) => (
                <div key={e.id}>
                  {e.confirmation && (
                    <p className="text-muted-foreground">{e.confirmation}</p>
                  )}
                  <p className="text-xs text-muted-foreground">
                    Captured: {new Date(e.captured_at).toLocaleString()}
                  </p>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
