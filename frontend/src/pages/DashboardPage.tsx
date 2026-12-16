import { useEffect, useState } from 'react';
import { AlertCircle, CheckCircle2, Clock, FileText, Loader2, XCircle } from 'lucide-react';
import { apiClient, ApiError } from '../api/client';
import { StatusBadge } from '../components/StatusBadge';
import type { ResearchTaskDetailResponse } from '../types/api';

interface DashboardPageProps {
  apiKey: string;
  onSelectTask: (taskId: string) => void;
  onNewTask: () => void;
}

export function DashboardPage({ apiKey, onSelectTask, onNewTask }: DashboardPageProps) {
  const [tasks, setTasks] = useState<ResearchTaskDetailResponse[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!apiKey) return;
    setLoading(true);
    setError(null);
    apiClient
      .listTasks({ limit: 50, offset: 0 }, apiKey)
      .then((res) => {
        setTasks(res.items);
        setTotal(res.total);
      })
      .catch((err) => {
        setError(err instanceof ApiError ? err.message : 'Failed to load dashboard data.');
      })
      .finally(() => setLoading(false));
  }, [apiKey]);

  const completed = tasks.filter((t) => t.status === 'COMPLETED').length;
  const running = tasks.filter((t) => t.status === 'RUNNING' || t.status === 'PENDING').length;
  const awaiting = tasks.filter((t) => t.status === 'AWAITING_APPROVAL').length;
  const failed = tasks.filter((t) => t.status === 'FAILED' || t.status === 'REJECTED').length;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-100">
            Dashboard Overview
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Monitor multi-agent research workflows and human approval gates.
          </p>
        </div>
        <button
          onClick={onNewTask}
          className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-500"
        >
          New Research Task
        </button>
      </div>

      {!apiKey && (
        <div className="rounded-xl border border-amber-800/60 bg-amber-950/30 p-4 text-sm text-amber-200">
          Enter your <code className="font-mono">X-API-Key</code> in <strong>API Key & Settings</strong> to load live tasks.
        </div>
      )}

      {error && (
        <div className="flex items-center gap-2 rounded-xl border border-red-800/60 bg-red-950/30 p-4 text-sm text-red-200">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Total Tasks" value={total} icon={FileText} color="text-slate-300" />
        <StatCard label="Completed" value={completed} icon={CheckCircle2} color="text-emerald-400" />
        <StatCard label="Awaiting Approval" value={awaiting} icon={Clock} color="text-amber-400" />
        <StatCard
          label="Running / Failed"
          value={`${running} / ${failed}`}
          icon={running > 0 ? Loader2 : XCircle}
          color="text-blue-400"
        />
      </div>

      <div className="rounded-xl border border-slate-800 bg-slate-900/60">
        <div className="border-b border-slate-800 px-5 py-4">
          <h2 className="text-sm font-semibold text-slate-200">Recent Research Tasks</h2>
        </div>
        {loading ? (
          <div className="flex items-center justify-center p-10 text-sm text-slate-400">
            <Loader2 className="mr-2 h-4 w-4 animate-spin" /> Loading tasks...
          </div>
        ) : tasks.length === 0 ? (
          <div className="p-10 text-center text-sm text-slate-500">
            No research tasks found.
          </div>
        ) : (
          <div className="divide-y divide-slate-800/80">
            {tasks.slice(0, 8).map((task) => (
              <button
                key={task.task_id}
                onClick={() => onSelectTask(task.task_id)}
                className="flex w-full items-center justify-between gap-4 px-5 py-4 text-left transition-colors hover:bg-slate-800/40"
              >
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium text-slate-100">
                    {task.research_query}
                  </p>
                  <p className="mt-1 text-xs text-slate-400">
                    Provider: {task.selected_provider} · Revisions: {task.revision_count}
                  </p>
                </div>
                <StatusBadge status={task.status} />
              </button>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

function StatCard({
  label,
  value,
  icon: Icon,
  color,
}: {
  label: string;
  value: number | string;
  icon: typeof FileText;
  color: string;
}) {
  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5">
      <div className="flex items-center justify-between">
        <span className="text-xs font-medium uppercase tracking-wider text-slate-400">{label}</span>
        <Icon className={`h-4 w-4 ${color}`} />
      </div>
      <p className="mt-3 text-2xl font-semibold text-slate-100">{value}</p>
    </div>
  );
}
