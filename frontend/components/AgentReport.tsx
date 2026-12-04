'use client';

import { BarChart3, TrendingUp, AlertTriangle, CheckCircle2, Clock } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { Separator } from '@/components/ui/separator';

export interface AgentMetrics {
  totalSteps: number;
  completedSteps: number;
  failedSteps: number;
  skippedSteps: number;
  successRate: number;
  startTime: string;
  endTime?: string;
  duration?: number; // in seconds
  errors: Array<{
    step: string;
    error: string;
    recoverable: boolean;
  }>;
  warnings: string[];
}

interface AgentReportProps {
  metrics: AgentMetrics;
  loading?: boolean;
}

export function AgentReport({ metrics, loading = false }: AgentReportProps) {
  if (loading) {
    return (
      <div className="space-y-4">
        {[1, 2, 3].map((n) => (
          <div key={n} className="h-24 bg-muted rounded-lg animate-pulse" />
        ))}
      </div>
    );
  }

  const formatDuration = (seconds?: number) => {
    if (!seconds) return 'N/A';
    const minutes = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${minutes}m ${secs}s`;
  };

  return (
    <div className="space-y-6">
      {/* Summary cards */}
      <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
        <div className="rounded-lg border border-border bg-card p-4">
          <p className="text-xs text-muted-foreground mb-1">Total Steps</p>
          <p className="text-2xl font-bold">{metrics.totalSteps}</p>
        </div>
        <div className="rounded-lg border border-border bg-card p-4">
          <p className="text-xs text-muted-foreground mb-1">Completed</p>
          <p className="text-2xl font-bold text-green-500">{metrics.completedSteps}</p>
        </div>
        <div className="rounded-lg border border-border bg-card p-4">
          <p className="text-xs text-muted-foreground mb-1">Failed</p>
          <p className="text-2xl font-bold text-red-500">{metrics.failedSteps}</p>
        </div>
        <div className="rounded-lg border border-border bg-card p-4">
          <p className="text-xs text-muted-foreground mb-1">Success Rate</p>
          <p className="text-2xl font-bold">{metrics.successRate}%</p>
        </div>
      </div>

      {/* Timing info */}
      <div className="rounded-lg border border-border bg-card p-4">
        <div className="flex items-center gap-2 mb-3">
          <Clock className="h-4 w-4 text-muted-foreground" />
          <h3 className="font-semibold text-sm">Execution Time</h3>
        </div>
        <div className="space-y-2 text-sm">
          <p>
            <span className="text-muted-foreground">Started:</span>{' '}
            <span className="font-mono">{new Date(metrics.startTime).toLocaleString()}</span>
          </p>
          {metrics.endTime && (
            <p>
              <span className="text-muted-foreground">Ended:</span>{' '}
              <span className="font-mono">{new Date(metrics.endTime).toLocaleString()}</span>
            </p>
          )}
          {metrics.duration && (
            <p>
              <span className="text-muted-foreground">Duration:</span>{' '}
              <span className="font-mono">{formatDuration(metrics.duration)}</span>
            </p>
          )}
        </div>
      </div>

      {/* Warnings */}
      {metrics.warnings.length > 0 && (
        <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-4">
          <div className="flex items-center gap-2 mb-2">
            <AlertTriangle className="h-4 w-4 text-amber-600 dark:text-amber-400" />
            <h3 className="font-semibold text-sm text-amber-700 dark:text-amber-300">
              Warnings ({metrics.warnings.length})
            </h3>
          </div>
          <ul className="space-y-1">
            {metrics.warnings.map((warning, idx) => (
              <li key={idx} className="text-xs text-amber-700 dark:text-amber-300">
                • {warning}
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Errors */}
      {metrics.errors.length > 0 && (
        <div className="rounded-lg border border-red-500/30 bg-red-500/10 p-4">
          <div className="flex items-center gap-2 mb-3">
            <AlertTriangle className="h-4 w-4 text-red-600 dark:text-red-400" />
            <h3 className="font-semibold text-sm text-red-700 dark:text-red-300">
              Errors ({metrics.errors.length})
            </h3>
          </div>
          <div className="space-y-3">
            {metrics.errors.map((err, idx) => (
              <div key={idx} className="rounded p-2 bg-red-500/5 border border-red-500/20">
                <div className="flex items-start justify-between gap-2 mb-1">
                  <p className="text-xs font-mono text-red-700 dark:text-red-300">{err.step}</p>
                  {err.recoverable && (
                    <Badge className="text-xs bg-orange-500/15 text-orange-700 dark:text-orange-300">
                      Recoverable
                    </Badge>
                  )}
                </div>
                <p className="text-xs text-muted-foreground">{err.error}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Success indicator */}
      {metrics.failedSteps === 0 && metrics.errors.length === 0 && (
        <div className="rounded-lg border border-green-500/30 bg-green-500/10 p-4 text-center">
          <CheckCircle2 className="h-5 w-5 text-green-600 dark:text-green-400 mx-auto mb-2" />
          <p className="text-sm font-medium text-green-700 dark:text-green-300">
            Agent run completed successfully
          </p>
        </div>
      )}
    </div>
  );
}
