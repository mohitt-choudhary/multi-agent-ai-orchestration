import { useCallback, useEffect, useState } from 'react';
import Markdown from 'react-markdown';
import {
  AlertCircle,
  ArrowLeft,
  Check,
  Copy,
  Download,
  ExternalLink,
  Loader2,
  X,
} from 'lucide-react';
import { apiClient, ApiError } from '../api/client';
import { AgentPipeline } from '../components/AgentPipeline';
import { StatusBadge } from '../components/StatusBadge';
import type { ReportDetailResponse, ResearchTaskDetailResponse } from '../types/api';

interface TaskDetailPageProps {
  taskId: string;
  apiKey: string;
  onBack: () => void;
}

export function TaskDetailPage({ taskId, apiKey, onBack }: TaskDetailPageProps) {
  const [task, setTask] = useState<ResearchTaskDetailResponse | null>(null);
  const [report, setReport] = useState<ReportDetailResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState('');
  const [submittingDecision, setSubmittingDecision] = useState(false);
  const [copied, setCopied] = useState(false);

  const handleCopyMarkdown = async () => {
    if (!report?.final_markdown) return;
    await navigator.clipboard.writeText(report.final_markdown);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleDownloadMarkdown = () => {
    if (!report?.final_markdown) return;
    const slug = report.title
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, '-')
      .replace(/^-|-$/g, '')
      .slice(0, 60);
    const blob = new Blob([report.final_markdown], { type: 'text/markdown;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${slug || 'research-report'}-v${report.version}.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const fetchTaskAndReport = useCallback(async () => {
    if (!apiKey) return;
    try {
      const t = await apiClient.getTask(taskId, apiKey);
      setTask(t);
      if (t.status === 'AWAITING_APPROVAL' || t.status === 'COMPLETED') {
        try {
          const rep = await apiClient.getReport(taskId, apiKey);
          setReport(rep);
        } catch (err) {
          if (!(err instanceof ApiError && err.status === 404)) {
            throw err;
          }
        }
      }
      setError(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to load task details.');
    } finally {
      setLoading(false);
    }
  }, [taskId, apiKey]);

  useEffect(() => {
    fetchTaskAndReport();
  }, [fetchTaskAndReport]);

  useEffect(() => {
    if (!task) return;
    const isActive = task.status === 'PENDING' || task.status === 'RUNNING';
    if (!isActive) return;

    const timer = setInterval(fetchTaskAndReport, 3000);
    return () => clearInterval(timer);
  }, [task, fetchTaskAndReport]);

  const handleDecision = async (decision: 'approve' | 'reject') => {
    if (!apiKey) return;
    setSubmittingDecision(true);
    setError(null);
    try {
      await apiClient.submitDecision(
        taskId,
        { decision, feedback: feedback.trim() || undefined },
        apiKey
      );
      setFeedback('');
      await fetchTaskAndReport();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to submit decision.');
    } finally {
      setSubmittingDecision(false);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center p-16 text-sm text-slate-400">
        <Loader2 className="mr-2 h-5 w-5 animate-spin" /> Loading task details...
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <button
        onClick={onBack}
        className="inline-flex items-center gap-1.5 text-sm text-slate-400 hover:text-slate-200"
      >
        <ArrowLeft className="h-4 w-4" /> Back
      </button>

      {error && (
        <div className="flex items-center gap-2 rounded-xl border border-red-800/60 bg-red-950/30 p-4 text-sm text-red-200">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {task && (
        <>
          <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-6">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div className="space-y-1">
                <span className="font-mono text-xs text-slate-500">{task.task_id}</span>
                <h1 className="text-xl font-semibold text-slate-100">{task.research_query}</h1>
                <p className="text-xs text-slate-400">
                  Provider: {task.selected_provider} · Revisions: {task.revision_count}
                </p>
              </div>
              <div className="flex items-center gap-2.5">
                {(task.status === 'PENDING' || task.status === 'RUNNING') && (
                  <span className="inline-flex items-center gap-1.5 rounded-full border border-blue-800/70 bg-blue-950/40 px-2.5 py-0.5 text-xs text-blue-300">
                    <Loader2 className="h-3 w-3 animate-spin" />
                    Updating live...
                  </span>
                )}
                <StatusBadge status={task.status} />
              </div>
            </div>

            {task.error_message && (
              <div className="mt-4 rounded-lg border border-red-800/60 bg-red-950/30 p-3 text-xs text-red-200">
                {task.error_message}
              </div>
            )}
          </div>

          <AgentPipeline status={task.status} workflowStatus={task.workflow_status} />

          {task.status === 'AWAITING_APPROVAL' && (
            <div className="rounded-xl border border-amber-800/60 bg-amber-950/20 p-6">
              <h2 className="text-sm font-semibold text-amber-200">
                Human-in-the-Loop Approval Required
              </h2>
              <p className="mt-1 text-xs text-slate-300">
                Review the generated report below, then approve to finalize or reject with feedback
                for controlled revision.
              </p>
              <textarea
                rows={2}
                value={feedback}
                onChange={(e) => setFeedback(e.target.value)}
                placeholder="Optional feedback (recommended if rejecting)..."
                className="mt-3 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 placeholder-slate-500 focus:border-indigo-500 focus:outline-none"
              />
              <div className="mt-4 flex flex-wrap gap-3">
                <button
                  disabled={submittingDecision}
                  onClick={() => handleDecision('approve')}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-500 disabled:opacity-50"
                >
                  <Check className="h-4 w-4" /> Approve Report
                </button>
                <button
                  disabled={submittingDecision}
                  onClick={() => handleDecision('reject')}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-rose-600 px-4 py-2 text-sm font-medium text-white hover:bg-rose-500 disabled:opacity-50"
                >
                  <X className="h-4 w-4" /> Reject & Revise
                </button>
              </div>
            </div>
          )}

          {report && (
            <div className="space-y-6 rounded-xl border border-slate-800 bg-slate-900/60 p-6">
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 pb-4">
                <div>
                  <h2 className="text-lg font-semibold text-slate-100">{report.title}</h2>
                  <p className="text-xs text-slate-400">
                    Version {report.version} · Status: {report.status}
                  </p>
                </div>
                {report.final_markdown && (
                  <div className="flex flex-wrap gap-2">
                    <button
                      type="button"
                      onClick={handleCopyMarkdown}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-800"
                    >
                      {copied ? (
                        <Check className="h-3.5 w-3.5 text-emerald-400" />
                      ) : (
                        <Copy className="h-3.5 w-3.5" />
                      )}
                      {copied ? 'Copied' : 'Copy Report'}
                    </button>
                    <button
                      type="button"
                      onClick={handleDownloadMarkdown}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-800"
                    >
                      <Download className="h-3.5 w-3.5" />
                      Download .md
                    </button>
                  </div>
                )}
              </div>

              {report.final_markdown && (
                <div className="max-w-none space-y-4 text-sm leading-relaxed text-slate-200">
                  <Markdown
                    components={{
                      h1: ({ children }) => (
                        <h1 className="mt-6 border-b border-slate-800 pb-2 text-2xl font-bold text-slate-100">
                          {children}
                        </h1>
                      ),
                      h2: ({ children }) => (
                        <h2 className="mt-6 text-xl font-semibold text-slate-100">{children}</h2>
                      ),
                      h3: ({ children }) => (
                        <h3 className="mt-4 text-base font-semibold text-slate-200">{children}</h3>
                      ),
                      p: ({ children }) => <p className="leading-7 text-slate-300">{children}</p>,
                      ul: ({ children }) => (
                        <ul className="list-disc space-y-1.5 pl-6 text-slate-300">{children}</ul>
                      ),
                      ol: ({ children }) => (
                        <ol className="list-decimal space-y-1.5 pl-6 text-slate-300">{children}</ol>
                      ),
                      li: ({ children }) => <li className="leading-6">{children}</li>,
                      blockquote: ({ children }) => (
                        <blockquote className="border-l-2 border-indigo-500 bg-slate-950/60 px-4 py-2 italic text-slate-300">
                          {children}
                        </blockquote>
                      ),
                      code: ({ children, className }) => {
                        const isBlock = Boolean(className);
                        return isBlock ? (
                          <code className="block overflow-x-auto rounded-lg border border-slate-800 bg-slate-950 p-3 font-mono text-xs text-slate-200">
                            {children}
                          </code>
                        ) : (
                          <code className="rounded bg-slate-800 px-1.5 py-0.5 font-mono text-xs text-indigo-300">
                            {children}
                          </code>
                        );
                      },
                      a: ({ href, children }) => (
                        <a
                          href={href}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="text-indigo-400 underline hover:text-indigo-300"
                        >
                          {children}
                        </a>
                      ),
                    }}
                  >
                    {report.final_markdown}
                  </Markdown>
                </div>
              )}

              {report.sources && report.sources.length > 0 && (
                <div className="border-t border-slate-800 pt-4">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                    Sources ({report.sources.length})
                  </h3>
                  <ul className="mt-2 space-y-1.5">
                    {report.sources.map((src, idx) => (
                      <li key={idx} className="text-xs">
                        {src.url ? (
                          <a
                            href={src.url}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1 text-indigo-400 hover:underline"
                          >
                            {src.title || src.url}
                            <ExternalLink className="h-3 w-3" />
                          </a>
                        ) : (
                          <span className="text-slate-400">{src.title}</span>
                        )}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}
        </>
      )}
    </div>
  );
}
