import type { TaskStatus } from '../types/api';

const STATUS_STYLES: Record<TaskStatus, string> = {
  PENDING: 'bg-slate-800 text-slate-300 border-slate-700',
  RUNNING: 'bg-blue-950/70 text-blue-300 border-blue-800',
  AWAITING_APPROVAL: 'bg-amber-950/70 text-amber-300 border-amber-700',
  COMPLETED: 'bg-emerald-950/70 text-emerald-300 border-emerald-700',
  REJECTED: 'bg-rose-950/70 text-rose-300 border-rose-800',
  FAILED: 'bg-red-950/70 text-red-300 border-red-800',
};

export function StatusBadge({ status }: { status: TaskStatus }) {
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium ${STATUS_STYLES[status]}`}
    >
      {status.replace('_', ' ')}
    </span>
  );
}
