import { CheckCircle2, Circle, Loader2, XCircle } from 'lucide-react';
import type { TaskStatus } from '../types/api';

const STAGES = [
  { key: 'research', label: 'Research Agent', desc: 'Web search & evidence' },
  { key: 'planning', label: 'Planning Agent', desc: 'Themes & outline' },
  { key: 'writing', label: 'Writing Agent', desc: 'Cited draft & Markdown' },
  { key: 'review', label: 'Review Agent', desc: 'Quality & grounding' },
] as const;

function getCompletedIndex(status: TaskStatus, workflowStatus: string | null): number {
  if (status === 'COMPLETED' || status === 'AWAITING_APPROVAL') return 4;
  if (!workflowStatus) return status === 'RUNNING' ? 0 : -1;
  const wf = workflowStatus.toUpperCase();
  if (wf.includes('REVIEW')) return 4;
  if (wf.includes('WRITING')) return 3;
  if (wf.includes('PLANNING')) return 2;
  if (wf.includes('RESEARCH')) return 1;
  return 0;
}

export function AgentPipeline({
  status,
  workflowStatus,
}: {
  status: TaskStatus;
  workflowStatus: string | null;
}) {
  const completedCount = getCompletedIndex(status, workflowStatus);
  const isFailed = status === 'FAILED' || status === 'REJECTED';

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-400">
        <span className="font-medium uppercase tracking-wider text-slate-300">
          Agent Execution Pipeline
        </span>
        <span>
          Stage: <span className="font-mono text-slate-200">{workflowStatus || status}</span>
        </span>
      </div>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {STAGES.map((stage, idx) => {
          const done = idx < completedCount;
          const active = !isFailed && status === 'RUNNING' && idx === completedCount;
          const failedHere = isFailed && idx === completedCount;
          const stateLabel = done
            ? 'Completed'
            : active
              ? 'Running'
              : failedHere
                ? 'Failed'
                : 'Pending';

          return (
            <div
              key={stage.key}
              className={`rounded-xl border p-4 transition-colors ${
                done
                  ? 'border-emerald-800/70 bg-emerald-950/20'
                  : active
                    ? 'animate-pulse border-blue-600 bg-blue-950/30'
                    : failedHere
                      ? 'border-red-800 bg-red-950/30'
                      : 'border-slate-800 bg-slate-900/60'
              }`}
            >
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium uppercase tracking-wider text-slate-400">
                  Step {idx + 1} · {stateLabel}
                </span>
                {done ? (
                  <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                ) : active ? (
                  <Loader2 className="h-4 w-4 animate-spin text-blue-400" />
                ) : failedHere ? (
                  <XCircle className="h-4 w-4 text-red-400" />
                ) : (
                  <Circle className="h-4 w-4 text-slate-600" />
                )}
              </div>
              <p className="mt-2 text-sm font-semibold text-slate-100">{stage.label}</p>
              <p className="mt-0.5 text-xs text-slate-400">{stage.desc}</p>
            </div>
          );
        })}
      </div>
    </div>
  );
}
