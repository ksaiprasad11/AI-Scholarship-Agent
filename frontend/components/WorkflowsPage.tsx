"use client";

import { useEffect, useState } from "react";
import { Database, Trash2, AlertCircle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { listWorkflows, deleteWorkflow } from "@/lib/api";
import type { WorkflowMemory } from "@/lib/types";
import { toast } from "sonner";

export function WorkflowsPage() {
  const [workflows, setWorkflows] = useState<WorkflowMemory[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    try {
      setLoading(true);
      setError(null);
      const data = await listWorkflows();
      setWorkflows(data);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { load(); }, []);

  async function handleDelete(id: string) {
    if (!confirm("Delete this workflow memory? The agent will re-learn from scratch next visit."))
      return;
    try {
      await deleteWorkflow(id);
      toast.success("Workflow memory deleted.");
      load();
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Workflow Memories</h1>
          <p className="text-sm text-muted-foreground mt-1">
            Learned portal workflows — the agent reuses these to save time on
            future visits.
          </p>
        </div>
      </div>

      {loading && (
        <div className="space-y-3">
          {[1, 2].map((n) => (
            <Skeleton key={n} className="h-24 w-full rounded-lg" />
          ))}
        </div>
      )}

      {error && (
        <div className="flex items-center gap-2 text-destructive text-sm">
          <AlertCircle className="h-4 w-4" /> {error}
        </div>
      )}

      {!loading && !error && workflows.length === 0 && (
        <Card className="border-dashed">
          <CardContent className="flex flex-col items-center gap-3 py-12 text-center">
            <Database className="h-10 w-10 text-muted-foreground" />
            <p className="text-muted-foreground text-sm">
              No workflow memories yet.
            </p>
            <p className="text-xs text-muted-foreground max-w-sm">
              Memories are created automatically the first time the agent
              explores a scholarship portal.
            </p>
          </CardContent>
        </Card>
      )}

      {!loading && workflows.map((wf) => (
        <Card key={wf.id}>
          <CardHeader className="pb-2">
            <div className="flex items-start justify-between gap-2">
              <div>
                <CardTitle className="text-base font-mono text-sm">
                  {wf.domain}
                </CardTitle>
                <p className="text-xs text-muted-foreground mt-0.5">
                  Updated: {new Date(wf.updated_at).toLocaleString()}
                </p>
              </div>
              <div className="flex items-center gap-2 shrink-0">
                <Badge variant="secondary">v{wf.version}</Badge>
                <Badge variant="outline">
                  {wf.steps?.length ?? 0} steps
                </Badge>
                <Button
                  variant="ghost"
                  size="icon"
                  className="text-destructive hover:text-destructive h-8 w-8"
                  onClick={() => handleDelete(wf.id)}
                >
                  <Trash2 className="h-4 w-4" />
                </Button>
              </div>
            </div>
          </CardHeader>

          {wf.steps && wf.steps.length > 0 && (
            <CardContent>
              <ol className="text-xs text-muted-foreground space-y-0.5 list-decimal list-inside">
                {wf.steps.slice(0, 5).map((step) => (
                  <li key={step.step_id}>
                    <span className="font-medium text-foreground">
                      [{step.type}]
                    </span>{" "}
                    {step.description}
                  </li>
                ))}
                {wf.steps.length > 5 && (
                  <li className="text-muted-foreground">
                    … and {wf.steps.length - 5} more steps
                  </li>
                )}
              </ol>
            </CardContent>
          )}
        </Card>
      ))}
    </div>
  );
}
