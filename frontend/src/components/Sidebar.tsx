import {
  Activity,
  ChevronLeft,
  ChevronRight,
  History,
  KeyRound,
  LayoutDashboard,
  PlusCircle,
} from 'lucide-react';

export type NavPage = 'dashboard' | 'new' | 'history' | 'settings' | 'detail';

interface SidebarProps {
  currentPage: NavPage;
  onNavigate: (page: NavPage) => void;
  collapsed: boolean;
  onToggleCollapse: () => void;
  apiConnected: boolean | null;
  hasApiKey: boolean;
}

const NAV_ITEMS: Array<{ id: Exclude<NavPage, 'detail'>; label: string; icon: typeof LayoutDashboard }> = [
  { id: 'dashboard', label: 'Overview', icon: LayoutDashboard },
  { id: 'new', label: 'New Research', icon: PlusCircle },
  { id: 'history', label: 'Task History', icon: History },
  { id: 'settings', label: 'API Key & Settings', icon: KeyRound },
];

export function Sidebar({
  currentPage,
  onNavigate,
  collapsed,
  onToggleCollapse,
  apiConnected,
  hasApiKey,
}: SidebarProps) {
  return (
    <aside
      className={`flex flex-col border-r border-slate-800 bg-slate-900/90 transition-all duration-200 ${
        collapsed ? 'w-16' : 'w-64'
      }`}
    >
      <div className="flex h-16 items-center justify-between border-b border-slate-800 px-4">
        {!collapsed && (
          <div className="flex items-center gap-2">
            <Activity className="h-5 w-5 text-indigo-400" />
            <span className="text-sm font-semibold tracking-tight text-slate-100">
              Orchestrator AI
            </span>
          </div>
        )}
        <button
          onClick={onToggleCollapse}
          aria-label="Toggle sidebar"
          className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-slate-200"
        >
          {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
        </button>
      </div>

      <nav className="flex-1 space-y-1 p-3">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const active = currentPage === item.id;
          return (
            <button
              key={item.id}
              onClick={() => onNavigate(item.id)}
              className={`flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${
                active
                  ? 'bg-indigo-600/20 text-indigo-300'
                  : 'text-slate-400 hover:bg-slate-800/70 hover:text-slate-200'
              }`}
            >
              <Icon className="h-4 w-4 shrink-0" />
              {!collapsed && <span>{item.label}</span>}
            </button>
          );
        })}
      </nav>

      <div className="space-y-1.5 border-t border-slate-800 p-3">
        <div className="flex items-center gap-2.5 rounded-lg bg-slate-950/60 px-3 py-2 text-xs">
          <span
            className={`h-2 w-2 shrink-0 rounded-full ${
              apiConnected === true
                ? 'bg-emerald-400'
                : apiConnected === false
                  ? 'bg-red-400'
                  : 'bg-slate-500'
            }`}
          />
          {!collapsed && (
            <span className="text-slate-400">
              {apiConnected === true
                ? 'API Connected'
                : apiConnected === false
                  ? 'API Unavailable'
                  : 'Checking API...'}
            </span>
          )}
        </div>
        {!collapsed && (
          <div className="flex items-center gap-2.5 rounded-lg bg-slate-950/60 px-3 py-1.5 text-xs">
            <span
              className={`h-2 w-2 shrink-0 rounded-full ${
                hasApiKey ? 'bg-indigo-400' : 'bg-amber-400'
              }`}
            />
            <span className="text-slate-400">
              {hasApiKey ? 'Key Configured' : 'No API Key'}
            </span>
          </div>
        )}
      </div>
    </aside>
  );
}
