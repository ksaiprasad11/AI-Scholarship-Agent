'use client';

import { Clock, CheckCircle, AlertCircle, Zap, FileText, BarChart3 } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Separator } from '@/components/ui/separator';

export type RunTab = 'activity' | 'audit' | 'report';

interface AgentRunNavProps {
  activeTab: RunTab;
  onTabChange: (tab: RunTab) => void;
  runId: string;
  status?: 'running' | 'completed' | 'failed' | 'awaiting_approval';
  stepCount?: number;
  successCount?: number;
}

export function AgentRunNav({
  activeTab,
  onTabChange,
  runId,
  status = 'running',
  stepCount = 0,
  successCount = 0,
}: AgentRunNavProps) {
  const getStatusColor = (s: string) => {
    switch (s) {
      case 'running':
        return 'bg-blue-500/15 text-blue-700 dark:text-blue-300';
      case 'completed':
        return 'bg-green-500/15 text-green-700 dark:text-green-300';
      case 'failed':
        return 'bg-red-500/15 text-red-700 dark:text-red-300';
      case 'awaiting_approval':
        return 'bg-amber-500/15 text-amber-700 dark:text-amber-300';
      default:
        return 'bg-muted text-muted-foreground';
    }
  };

  const getStatusIcon = (s: string) => {
    switch (s) {
      case 'running':
        return <Zap className="h-3 w-3 mr-1 animate-pulse" />;
      case 'completed':
        return <CheckCircle className="h-3 w-3 mr-1" />;
      case 'failed':
        return <AlertCircle className="h-3 w-3 mr-1" />;
      case 'awaiting_approval':
        return <Clock className="h-3 w-3 mr-1" />;
      default:
        return null;
    }
  };

  return (
    <div className="border-b border-border">
      <div className="max-w-4xl mx-auto px-4 py-4">
        {/* Header with status */}
        <div className="flex items-center justify-between mb-4 flex-wrap gap-2">
          <div>
            <h1 className="text-2xl font-bold tracking-tight">Agent Run</h1>
            <p className="text-sm text-muted-foreground mt-1">ID: {runId}</p>
          </div>
          <Badge className={getStatusColor(status)}>
            {getStatusIcon(status)}
            {status === 'awaiting_approval' ? 'Awaiting Approval' : status.charAt(0).toUpperCase() + status.slice(1)}
          </Badge>
        </div>

        {/* Progress summary */}
        {stepCount > 0 && (
          <div className="text-xs text-muted-foreground mb-4">
            <span className="font-semibold text-foreground">{successCount}</span> of{' '}
            <span className="font-semibold text-foreground">{stepCount}</span> steps completed
          </div>
        )}

        <Separator className="mb-4" />

        {/* Navigation tabs */}
        <div className="flex gap-2">
          <button
            onClick={() => onTabChange('activity')}
            className={`px-3 py-2 text-sm font-medium rounded-md transition-colors flex items-center gap-2 ${
              activeTab === 'activity'
                ? 'bg-primary text-primary-foreground'
                : 'text-muted-foreground hover:text-foreground hover:bg-muted'
            }`}
          >
            <Clock className="h-4 w-4" />
            Activity Feed
          </button>

          <button
            onClick={() => onTabChange('audit')}
            className={`px-3 py-2 text-sm font-medium rounded-md transition-colors flex items-center gap-2 ${
              activeTab === 'audit'
                ? 'bg-primary text-primary-foreground'
                : 'text-muted-foreground hover:text-foreground hover:bg-muted'
            }`}
          >
            <FileText className="h-4 w-4" />
            Audit Log
          </button>

          <button
            onClick={() => onTabChange('report')}
            className={`px-3 py-2 text-sm font-medium rounded-md transition-colors flex items-center gap-2 ${
              activeTab === 'report'
                ? 'bg-primary text-primary-foreground'
                : 'text-muted-foreground hover:text-foreground hover:bg-muted'
            }`}
          >
            <BarChart3 className="h-4 w-4" />
            Report
          </button>
        </div>
      </div>
    </div>
  );
}
