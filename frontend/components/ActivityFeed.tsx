"use client";

import { CheckCircle, XCircle, Loader2, SkipForward } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import type { RunStep, StepStatus } from "@/lib/types";

interface Props {
  steps: RunStep[];
}

const STATUS_ICON: Record<StepStatus, React.ReactNode> = {
  RUNNING: <Loader2 className="h-4 w-4 animate-spin text-primary" />,
  SUCCESS: <CheckCircle className="h-4 w-4 text-green-500" />,
  FAILED: <XCircle className="h-4 w-4 text-destructive" />,
  SKIPPED: <SkipForward className="h-4 w-4 text-muted-foreground" />,
};

const STATUS_BADGE: Record<StepStatus, "default" | "secondary" | "destructive" | "outline"> = {
  RUNNING: "default",
  SUCCESS: "secondary",
  FAILED: "destructive",
  SKIPPED: "outline",
};

export function ActivityFeed({ steps }: Props) {
  if (steps.length === 0) {
    return (
      <p className="text-sm text-muted-foreground italic">
        Waiting for the agent to start…
      </p>
    );
  }

  return (
    <ol className="space-y-2">
      {steps.map((step, i) => (
        <li
          key={step.id}
          className={cn(
            "flex items-start gap-3 rounded-md px-3 py-2 text-sm border",
            step.status === "RUNNING" && "border-primary/30 bg-primary/5",
            step.status === "SUCCESS" && "border-green-500/20 bg-green-500/5",
            step.status === "FAILED" && "border-destructive/30 bg-destructive/5",
            step.status === "SKIPPED" && "border-border bg-muted/30"
          )}
        >
          {/* Step number */}
          <span className="mt-0.5 shrink-0 text-xs text-muted-foreground w-5 text-right">
            {i + 1}.
          </span>

          {/* Icon */}
          <span className="mt-0.5 shrink-0">{STATUS_ICON[step.status]}</span>

          {/* Content */}
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="font-medium">{step.step_name}</span>
              <Badge variant={STATUS_BADGE[step.status]} className="text-xs">
                {step.status}
              </Badge>
              <span className="ml-auto text-xs text-muted-foreground shrink-0">
                {new Date(step.created_at).toLocaleTimeString()}
              </span>
            </div>

            {step.detail != null && typeof step.detail === "object" && (
              <div className="mt-1 text-xs text-muted-foreground">
                {(step.detail as { message?: string; [key: string]: unknown }).message || 
                 JSON.stringify(step.detail as Record<string, unknown>)}
              </div>
            )}
          </div>
        </li>
      ))}
    </ol>
  );
}
