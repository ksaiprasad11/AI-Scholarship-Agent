'use client';

import { Clock, CheckCircle, AlertCircle, XCircle, Info } from 'lucide-react';
import { Badge } from '@/components/ui/badge';

export interface AuditEntry {
  id: string;
  timestamp: string;
  level: 'info' | 'success' | 'warning' | 'error';
  action: string;
  details?: string;
  metadata?: Record<string, any>;
}

interface AgentAuditLogProps {
  entries: AuditEntry[];
  loading?: boolean;
}

export function AgentAuditLog({ entries, loading = false }: AgentAuditLogProps) {
  const getIcon = (level: string) => {
    switch (level) {
      case 'success':
        return <CheckCircle className="h-4 w-4 text-green-500" />;
      case 'error':
        return <XCircle className="h-4 w-4 text-red-500" />;
      case 'warning':
        return <AlertCircle className="h-4 w-4 text-amber-500" />;
      default:
        return <Info className="h-4 w-4 text-blue-500" />;
    }
  };

  const getLevelBadge = (level: string) => {
    switch (level) {
      case 'success':
        return 'bg-green-500/15 text-green-700 dark:text-green-300';
      case 'error':
        return 'bg-red-500/15 text-red-700 dark:text-red-300';
      case 'warning':
        return 'bg-amber-500/15 text-amber-700 dark:text-amber-300';
      default:
        return 'bg-blue-500/15 text-blue-700 dark:text-blue-300';
    }
  };

  if (loading) {
    return (
      <div className="space-y-3">
        {[1, 2, 3].map((n) => (
          <div key={n} className="h-16 bg-muted rounded-lg animate-pulse" />
        ))}
      </div>
    );
  }

  if (entries.length === 0) {
    return (
      <div className="text-center py-12">
        <Clock className="h-8 w-8 text-muted-foreground mx-auto mb-2" />
        <p className="text-muted-foreground text-sm">No audit entries yet.</p>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {entries.map((entry) => (
        <div
          key={entry.id}
          className="rounded-lg border border-border bg-card p-4 hover:border-primary/40 transition-colors"
        >
          <div className="flex items-start gap-3">
            <div className="mt-0.5">{getIcon(entry.level)}</div>
            <div className="flex-1 min-w-0">
              <div className="flex items-center gap-2 flex-wrap mb-1">
                <p className="font-medium text-sm">{entry.action}</p>
                <Badge className={`text-xs ${getLevelBadge(entry.level)}`}>
                  {entry.level}
                </Badge>
              </div>
              {entry.details && (
                <p className="text-sm text-muted-foreground mb-2">{entry.details}</p>
              )}
              <p className="text-xs text-muted-foreground">
                {new Date(entry.timestamp).toLocaleString()}
              </p>
              {entry.metadata && Object.keys(entry.metadata).length > 0 && (
                <div className="mt-2 p-2 bg-muted rounded text-xs">
                  <pre className="overflow-x-auto">
                    {JSON.stringify(entry.metadata, null, 2)}
                  </pre>
                </div>
              )}
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}
