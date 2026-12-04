'use client';

import { useEffect, useState } from 'react';
import { Zap, Loader2, AlertCircle, CheckCircle2, Clock, XCircle, Square } from 'lucide-react';
import { LinkButton } from '@/components/ui/link-button';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Skeleton } from '@/components/ui/skeleton';
import { Separator } from '@/components/ui/separator';
import { listRuns, cancelRun } from '@/lib/api';
import type { AgentRun, RunStatus } from '@/lib/types';
import { toast } from 'sonner';

const STATUS_COLORS: Record<RunStatus, string> = {
  CREATED: 'bg-muted text-muted-foreground',
  EXPLORING: 'bg-blue-500/15 text-blue-700 dark:text-blue-300',
  FILLING: 'bg-violet-500/15 text-violet-700 dark:text-violet-300',
  AWAITING_APPROVAL: 'bg-amber-500/15 text-amber-700 dark:text-amber-300',
  SUBMITTING: 'bg-orange-500/15 text-orange-700 dark:text-orange-300',
  COMPLETED: 'bg-green-500/15 text-green-700 dark:text-green-300',
  FAILED: 'bg-red-500/15 text-red-700 dark:text-red-300',
  CANCELLED: 'bg-muted text-muted-foreground',
  RECOVERING: 'bg-yellow-500/15 text-yellow-700 dark:text-yellow-300',
};

const STATUS_ICONS: Record<RunStatus, React.ReactNode> = {
  CREATED: <Clock className="h-3 w-3" />,
  EXPLORING: <Loader2 className="h-3 w-3 animate-spin" />,
  FILLING: <Loader2 className="h-3 w-3 animate-spin" />,
  AWAITING_APPROVAL: <AlertCircle className="h-3 w-3" />,
  SUBMITTING: <Loader2 className="h-3 w-3 animate-spin" />,
  COMPLETED: <CheckCircle2 className="h-3 w-3" />,
  FAILED: <XCircle className="h-3 w-3" />,
  CANCELLED: <XCircle className="h-3 w-3" />,
  RECOVERING: <AlertCircle className="h-3 w-3" />,
};

export default function AgentPage() {
  const [runs, setRuns] = useState<AgentRun[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [cancelling, setCancelling] = useState<string | null>(null);

  useEffect(() => {
    async function load() {
      try {
        setLoading(true);
        setError(null);
        const data = await listRuns();
        setRuns(data.sort((a, b) => new Date(b.started_at).getTime() - new Date(a.started_at).getTime()));
      } catch (e) {
        setError((e as Error).message);
      } finally {
        setLoading(false);
      }
    }
    load();
  }, []);

  async function handleCancel(runId: string) {
    setCancelling(runId);
    try {
      await cancelRun(runId);
      toast.success('Application stopped.');
      // Reload runs
      const data = await listRuns();
      setRuns(data.sort((a, b) => new Date(b.started_at).getTime() - new Date(a.started_at).getTime()));
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setCancelling(null);
    }
  }

  // Calculate statistics
  const completedRuns = runs.filter(r => r.status === 'COMPLETED').length;
  const failedRuns = runs.filter(r => r.status === 'FAILED').length;
  const successRate = runs.length > 0 ? Math.round((completedRuns / runs.length) * 100) : 0;

  return (
    <div className="mx-auto max-w-5xl">
      {/* Header */}
      <div className="mb-8">
        <div className="flex items-center gap-3 mb-2">
          <Zap className="h-8 w-8 text-primary" />
          <h1 className="text-3xl font-bold tracking-tight">Applied Scholarships</h1>
        </div>
        <p className="text-muted-foreground">Track agent automation for each scholarship application</p>
      </div>

      {/* Stats */}
      {!loading && !error && runs.length > 0 && (
        <>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4 mb-8">
            <div className="rounded-lg border border-border bg-card p-4">
              <p className="text-xs text-muted-foreground mb-1 font-medium">Total</p>
              <p className="text-3xl font-bold">{runs.length}</p>
            </div>
            <div className="rounded-lg border border-border bg-card p-4">
              <p className="text-xs text-muted-foreground mb-1 font-medium">Completed</p>
              <p className="text-3xl font-bold text-green-600">{completedRuns}</p>
            </div>
            <div className="rounded-lg border border-border bg-card p-4">
              <p className="text-xs text-muted-foreground mb-1 font-medium">Failed</p>
              <p className="text-3xl font-bold text-red-600">{failedRuns}</p>
            </div>
            <div className="rounded-lg border border-border bg-card p-4">
              <p className="text-xs text-muted-foreground mb-1 font-medium">Success</p>
              <p className="text-3xl font-bold">{successRate}%</p>
            </div>
          </div>
          <Separator className="mb-8" />
        </>
      )}

      {/* Loading state */}
      {loading && (
        <div className="space-y-3">
          {[1, 2, 3].map((n) => (
            <Skeleton key={n} className="h-20 w-full rounded-lg" />
          ))}
        </div>
      )}

      {/* Error state */}
      {error && (
        <div className="flex items-center gap-3 text-destructive text-sm bg-destructive/10 p-4 rounded-lg border border-destructive/20">
          <AlertCircle className="h-5 w-5 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Empty state */}
      {!loading && !error && runs.length === 0 && (
        <div className="rounded-lg border border-dashed border-muted-foreground/25 p-16 text-center">
          <Zap className="h-16 w-16 text-muted-foreground mx-auto mb-4 opacity-50" />
          <p className="text-lg text-muted-foreground mb-2 font-medium">No applications yet</p>
          <p className="text-sm text-muted-foreground mb-6">Go to Scholarships and start an application to track progress here.</p>
          <LinkButton href="/scholarships">Browse Scholarships</LinkButton>
        </div>
      )}

      {/* Applied scholarships list */}
      {!loading && !error && runs.length > 0 && (
        <div className="space-y-3">
          {runs.map((run) => {
            const isSuccess = run.status === 'COMPLETED';
            const isFailed = run.status === 'FAILED';
            const isRunning = ['CREATED', 'EXPLORING', 'FILLING', 'SUBMITTING', 'RECOVERING'].includes(run.status);
            const canCancel = isRunning && run.status !== 'AWAITING_APPROVAL';
            const completedSteps = run.steps.filter((s) => s.status === 'completed').length;
            const totalSteps = run.steps.length;
            const progress = totalSteps > 0 ? (completedSteps / totalSteps) * 100 : 0;

            return (
              <div
                key={run.id}
                className="rounded-lg border border-border bg-card hover:border-primary/40 transition-colors overflow-hidden"
              >
                <div className="p-4 space-y-3">
                  {/* Top row: Status and ID */}
                  <div className="flex items-center justify-between gap-3 flex-wrap">
                    <div className="flex-1 min-w-0">
                      <h3 className="font-semibold text-sm">Scholarship Application</h3>
                      <p className="text-xs text-muted-foreground font-mono mt-1 truncate">{run.id}</p>
                    </div>
                    <Badge className={STATUS_COLORS[run.status]}>
                      {STATUS_ICONS[run.status]}
                      <span className="ml-1.5 text-xs font-medium">{run.status.replace(/_/g, ' ').toLowerCase()}</span>
                    </Badge>
                  </div>

                  {/* Progress bar */}
                  {totalSteps > 0 && (
                    <div className="w-full bg-muted rounded-full h-2 overflow-hidden">
                      <div
                        className={`h-2 rounded-full transition-all ${
                          isSuccess ? 'bg-green-500' : isFailed ? 'bg-red-500' : isRunning ? 'bg-blue-500' : 'bg-muted-foreground'
                        }`}
                        style={{ width: `${progress}%` }}
                      />
                    </div>
                  )}

                  {/* Stats row */}
                  <div className="grid grid-cols-3 gap-4 md:grid-cols-5 text-xs">
                    <div>
                      <p className="text-muted-foreground">Steps</p>
                      <p className="font-semibold">
                        {completedSteps}/{totalSteps}
                      </p>
                    </div>
                    <div>
                      <p className="text-muted-foreground">Progress</p>
                      <p className="font-semibold">{Math.round(progress)}%</p>
                    </div>
                    <div>
                      <p className="text-muted-foreground">Started</p>
                      <p className="font-semibold">{new Date(run.started_at).toLocaleDateString()}</p>
                    </div>
                    <div className="hidden md:block">
                      <p className="text-muted-foreground">Time</p>
                      <p className="font-semibold">{new Date(run.started_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</p>
                    </div>
                    <div className="hidden md:block">
                      <p className="text-muted-foreground">Result</p>
                      <p className={`font-semibold ${isSuccess ? 'text-green-600' : isFailed ? 'text-red-600' : 'text-blue-600'}`}>
                        {isSuccess ? '✓ Done' : isFailed ? '✗ Failed' : isRunning ? '⟳ Active' : '○ Waiting'}
                      </p>
                    </div>
                  </div>

                  {/* Action buttons */}
                  <div className="flex gap-2 pt-2">
                    <LinkButton href={`/runs/${run.id}`} variant="outline" size="sm">
                      View Details
                    </LinkButton>
                    {canCancel && (
                      <Button
                        onClick={() => handleCancel(run.id)}
                        disabled={cancelling === run.id}
                        variant="ghost"
                        size="sm"
                        className="text-destructive hover:text-destructive ml-auto"
                      >
                        {cancelling === run.id ? (
                          <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" />
                        ) : (
                          <Square className="mr-1.5 h-3.5 w-3.5" />
                        )}
                        Stop
                      </Button>
                    )}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
