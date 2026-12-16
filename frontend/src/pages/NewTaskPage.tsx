import { useState, type FormEvent } from 'react';
import { AlertCircle, Loader2, Send } from 'lucide-react';
import { apiClient, ApiError } from '../api/client';
import type { LLMProvider } from '../types/api';

interface NewTaskPageProps {
  apiKey: string;
  onTaskCreated: (taskId: string) => void;
}

export function NewTaskPage({ apiKey, onTaskCreated }: NewTaskPageProps) {
  const [query, setQuery] = useState('');
  const [provider, setProvider] = useState<LLMProvider>('gemini');
  const [maxRevisions, setMaxRevisions] = useState(3);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    const trimmed = query.trim();
    if (trimmed.length < 5 || trimmed.length > 5000) {
      setError('Research query must be between 5 and 5000 characters.');
      return;
    }
    if (!apiKey) {
      setError('Please configure your X-API-Key in Settings before submitting.');
      return;
    }

    setSubmitting(true);
    setError(null);
    try {
      const res = await apiClient.createTask(
        {
          research_query: trimmed,
          selected_provider: provider,
          max_revisions: maxRevisions,
        },
        apiKey
      );
      onTaskCreated(res.task_id);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to submit research task.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-100">
          New Research Task
        </h1>
        <p className="mt-1 text-sm text-slate-400">
          Launch the Research → Planning → Writing → Review multi-agent pipeline.
        </p>
      </div>

      <form
        onSubmit={handleSubmit}
        className="space-y-5 rounded-xl border border-slate-800 bg-slate-900/60 p-6"
      >
        {error && (
          <div className="flex items-center gap-2 rounded-lg border border-red-800/60 bg-red-950/30 p-3 text-sm text-red-200">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        <div>
          <label className="block text-sm font-medium text-slate-200">Research Query</label>
          <textarea
            rows={4}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="e.g. Practical applications of multi-agent AI orchestration in enterprise software development in 2026."
            className="mt-2 w-full rounded-lg border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-sm text-slate-100 placeholder-slate-500 focus:border-indigo-500 focus:outline-none"
          />
          <p className="mt-1 text-xs text-slate-500">{query.trim().length} / 5000 characters</p>
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label className="block text-sm font-medium text-slate-200">LLM Provider</label>
            <select
              value={provider}
              onChange={(e) => setProvider(e.target.value as LLMProvider)}
              className="mt-2 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2.5 text-sm text-slate-100 focus:border-indigo-500 focus:outline-none"
            >
              <option value="gemini">Google Gemini</option>
              <option value="openai">OpenAI</option>
            </select>
          </div>

          <div>
            <label className="block text-sm font-medium text-slate-200">Max Revisions (1–10)</label>
            <input
              type="number"
              min={1}
              max={10}
              value={maxRevisions}
              onChange={(e) => setMaxRevisions(Number(e.target.value))}
              className="mt-2 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2.5 text-sm text-slate-100 focus:border-indigo-500 focus:outline-none"
            />
          </div>
        </div>

        <button
          type="submit"
          disabled={submitting}
          className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-5 py-2.5 text-sm font-medium text-white hover:bg-indigo-500 disabled:opacity-50"
        >
          {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
          {submitting ? 'Submitting...' : 'Start Research Workflow'}
        </button>
      </form>
    </div>
  );
}
