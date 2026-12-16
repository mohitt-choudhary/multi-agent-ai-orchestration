import { useEffect, useState } from 'react';
import { apiClient, setReachabilityListener } from './api/client';
import { Sidebar, type NavPage } from './components/Sidebar';
import { DashboardPage } from './pages/DashboardPage';
import { HistoryPage } from './pages/HistoryPage';
import { NewTaskPage } from './pages/NewTaskPage';
import { SettingsPage } from './pages/SettingsPage';
import { TaskDetailPage } from './pages/TaskDetailPage';

export function App() {
  const [page, setPage] = useState<NavPage>('dashboard');
  const [selectedTaskId, setSelectedTaskId] = useState<string | null>(null);
  const [apiKey, setApiKey] = useState<string>('');
  const [collapsed, setCollapsed] = useState(false);
  const [apiConnected, setApiConnected] = useState<boolean | null>(null);

  useEffect(() => {
    let cancelled = false;
    setReachabilityListener((connected) => {
      if (!cancelled) setApiConnected(connected);
    });
    const checkHealth = () => {
      apiClient
        .getHealth()
        .then((h) => {
          if (!cancelled) setApiConnected(h.status === 'ok');
        })
        .catch(() => {
          if (!cancelled) setApiConnected(false);
        });
    };

    checkHealth();
    const interval = setInterval(checkHealth, 30000);
    return () => {
      cancelled = true;
      setReachabilityListener(null);
      clearInterval(interval);
    };
  }, [apiKey]);

  const openTask = (taskId: string) => {
    setSelectedTaskId(taskId);
    setPage('detail');
  };

  return (
    <div className="flex min-h-screen bg-slate-950 text-slate-100">
      <Sidebar
        currentPage={page}
        onNavigate={setPage}
        collapsed={collapsed}
        onToggleCollapse={() => setCollapsed((c) => !c)}
        apiConnected={apiConnected}
        hasApiKey={Boolean(apiKey)}
      />

      <main className="flex-1 overflow-y-auto p-6 lg:p-8">
        {page === 'dashboard' && (
          <DashboardPage
            apiKey={apiKey}
            onSelectTask={openTask}
            onNewTask={() => setPage('new')}
          />
        )}
        {page === 'new' && <NewTaskPage apiKey={apiKey} onTaskCreated={openTask} />}
        {page === 'history' && <HistoryPage apiKey={apiKey} onSelectTask={openTask} />}
        {page === 'settings' && (
          <SettingsPage apiKey={apiKey} onSaveApiKey={setApiKey} />
        )}
        {page === 'detail' && selectedTaskId && (
          <TaskDetailPage
            taskId={selectedTaskId}
            apiKey={apiKey}
            onBack={() => setPage('history')}
          />
        )}
      </main>
    </div>
  );
}

export default App;
