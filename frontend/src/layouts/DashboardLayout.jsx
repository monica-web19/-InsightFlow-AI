import { useCallback, useEffect, useState } from 'react';
import { NavLink, useNavigate } from 'react-router-dom';
import {
  Activity,
  BarChart3,
  Bell,
  Bot,
  CheckCheck,
  ChevronLeft,
  ChevronRight,
  Cpu,
  Database,
  FileText,
  FolderKanban,
  HelpCircle,
  LayoutDashboard,
  LogOut,
  Menu,
  Settings,
  Sparkles,
  Trash2,
  X,
} from 'lucide-react';
import { BrandLogo } from '../components/common/BrandLogo';
import { ThemeToggle } from '../components/common/ThemeToggle';
import { useAuth } from '../hooks/useAuth';
import { useProject } from '../context/ProjectContext';
import { notificationService } from '../services/analystService';

export const SIDEBAR_NAV_ITEMS = [
  { label: 'Dashboard', to: '/dashboard', icon: LayoutDashboard },
  { label: 'My Workspaces', to: '/workspaces', icon: FolderKanban },
  { label: 'My Datasets', to: '/datasets', icon: Database },
  { label: 'AI Analyst', to: '/analyst', icon: Bot },
  { label: 'Document Intelligence', to: '/documents', icon: Sparkles },
  { label: 'Visualizations', to: '/visualizations', icon: BarChart3 },
  { label: 'ML Predictions', to: '/predictions', icon: Cpu },
  { label: 'Reports', to: '/reports', icon: FileText },
  { label: 'History', to: '/history', icon: Activity },
  { label: 'Settings', to: '/settings', icon: Settings },
  { label: 'Help & Support', to: '/help', icon: HelpCircle },
];

export function DashboardLayout({ children, title, subtitle }) {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [notifications, setNotifications] = useState([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const { user, signOut } = useAuth();
  const { projects, activeProjectId, selectProject } = useProject();
  const navigate = useNavigate();

  const loadNotifications = useCallback(async () => {
    if (!user) return;
    try {
      const data = await notificationService.list();
      setNotifications(data?.notifications || []);
      setUnreadCount(data?.unread_count || 0);
    } catch {
      // ignore transient errors
    }
  }, [user]);

  useEffect(() => {
    loadNotifications();
    const timer = setInterval(loadNotifications, 20000);
    return () => clearInterval(timer);
  }, [loadNotifications]);

  const handleLogout = async () => {
    await signOut();
    navigate('/signin');
  };

  const initials = (user?.full_name || 'U')
    .split(' ')
    .map((part) => part[0])
    .join('')
    .slice(0, 2)
    .toUpperCase();

  const renderNavLinks = (isMobile = false) => (
    <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
      {SIDEBAR_NAV_ITEMS.map((item) => {
        const Icon = item.icon;
        return (
          <NavLink
            key={item.to}
            to={item.to}
            onClick={() => isMobile && setMobileOpen(false)}
            className={({ isActive }) =>
              `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-colors duration-150 ${
                isActive
                  ? 'bg-plum-900 text-ivory-100 dark:bg-plum-800 dark:text-champagne-100 border border-champagne-400/40 shadow-sm'
                  : 'text-ink-700 dark:text-ink-400 hover:text-ink-900 dark:hover:text-ivory-100 hover:bg-ivory-200/70 dark:hover:bg-plum-850 border border-transparent'
              }`
            }
            title={collapsed && !isMobile ? item.label : undefined}
          >
            {({ isActive }) => (
              <>
                <Icon
                  className={`h-[18px] w-[18px] shrink-0 ${
                    isActive ? 'text-champagne-400' : 'text-plum-500 dark:text-champagne-400/80'
                  }`}
                />
                {(!collapsed || isMobile) && <span className="truncate">{item.label}</span>}
              </>
            )}
          </NavLink>
        );
      })}
    </nav>
  );

  return (
    <div className="min-h-screen flex bg-ivory-100 dark:bg-plum-950 text-ink-900 dark:text-ivory-100">
      {/* Desktop Sidebar */}
      <aside
        className={`hidden lg:flex flex-col border-r border-ink-900/10 dark:border-ivory-100/10 bg-ivory-50 dark:bg-plum-900 transition-all duration-200 sticky top-0 h-screen z-30 ${
          collapsed ? 'w-20' : 'w-64'
        }`}
      >
        <div className="h-16 px-4 flex items-center justify-between border-b border-ink-900/10 dark:border-ivory-100/10">
          {!collapsed ? (
            <BrandLogo to="/dashboard" size="sm" />
          ) : (
            <div className="mx-auto">
              <div className="h-9 w-9 rounded-xl bg-plum-900 border border-champagne-400/50 flex items-center justify-center text-champagne-400 font-bold text-sm">
                IF
              </div>
            </div>
          )}
          {!collapsed && (
            <button
              type="button"
              onClick={() => setCollapsed(true)}
              aria-label="Collapse sidebar"
              className="rounded-lg p-1.5 text-ink-500 hover:text-ink-900 dark:hover:text-ivory-100 hover:bg-ivory-200 dark:hover:bg-plum-800"
            >
              <ChevronLeft className="h-4 w-4" />
            </button>
          )}
        </div>

        {collapsed && (
          <button
            type="button"
            onClick={() => setCollapsed(false)}
            aria-label="Expand sidebar"
            className="mx-auto mt-3 rounded-lg p-1.5 text-ink-500 hover:text-ink-900 dark:hover:text-ivory-100 hover:bg-ivory-200 dark:hover:bg-plum-800"
          >
            <ChevronRight className="h-4 w-4" />
          </button>
        )}

        {renderNavLinks(false)}

        {/* Sidebar Footer User Card */}
        <div className="p-3 border-t border-ink-900/10 dark:border-ivory-100/10">
          <div
            className={`flex items-center gap-3 rounded-xl p-2 bg-ivory-100 dark:bg-plum-850 border border-ink-900/10 dark:border-ivory-100/10 ${
              collapsed ? 'justify-center' : ''
            }`}
          >
            {user?.avatar_url ? (
              <img
                src={user.avatar_url}
                alt={user.full_name}
                className="h-9 w-9 rounded-full object-cover border border-champagne-400/60 shrink-0"
              />
            ) : (
              <div className="h-9 w-9 rounded-full bg-plum-500 flex items-center justify-center text-xs font-bold text-ivory-50 shrink-0">
                {initials}
              </div>
            )}
            {!collapsed && (
              <div className="min-w-0 flex-1">
                <p className="truncate text-xs font-semibold text-ink-900 dark:text-ivory-100">
                  {user?.full_name}
                </p>
                <p className="truncate text-[11px] text-ink-500 dark:text-ink-400">{user?.email}</p>
              </div>
            )}
          </div>
          <button
            type="button"
            onClick={handleLogout}
            className={`mt-2 w-full flex items-center gap-2 rounded-xl px-3 py-2 text-xs font-semibold text-status-error hover:bg-status-error/10 transition-colors ${
              collapsed ? 'justify-center' : ''
            }`}
            title="Sign Out"
          >
            <LogOut className="h-4 w-4 shrink-0" />
            {!collapsed && <span>Sign Out</span>}
          </button>
        </div>
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div
            className="fixed inset-0 bg-plum-950/70 backdrop-blur-sm"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="relative z-10 w-72 max-w-[85vw] flex flex-col bg-ivory-50 dark:bg-plum-900 border-r border-ink-900/10 dark:border-ivory-100/10 h-full">
            <div className="h-16 px-4 flex items-center justify-between border-b border-ink-900/10 dark:border-ivory-100/10">
              <BrandLogo to="/dashboard" size="sm" />
              <button
                type="button"
                onClick={() => setMobileOpen(false)}
                className="rounded-lg p-1.5 text-ink-500 hover:text-ink-900 dark:hover:text-ivory-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            {renderNavLinks(true)}
            <div className="p-3 border-t border-ink-900/10 dark:border-ivory-100/10">
              <button
                type="button"
                onClick={handleLogout}
                className="w-full flex items-center justify-center gap-2 rounded-xl px-3 py-2.5 text-sm font-semibold text-status-error hover:bg-status-error/10"
              >
                <LogOut className="h-4 w-4" />
                Sign Out
              </button>
            </div>
          </aside>
        </div>
      )}

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-20 h-16 border-b border-ink-900/10 dark:border-ivory-100/10 bg-ivory-50/90 dark:bg-plum-950/90 backdrop-blur-md px-4 sm:px-8 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label="Open sidebar"
              className="lg:hidden rounded-xl p-2 border border-ink-900/15 dark:border-ivory-100/15 text-ink-900 dark:text-ivory-100"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="min-w-0">
              <h1 className="font-display text-lg font-bold truncate text-ink-900 dark:text-ivory-100">
                {title || 'Analytics Overview'}
              </h1>
              {subtitle && (
                <p className="hidden sm:block text-xs text-ink-500 dark:text-ink-400 truncate">
                  {subtitle}
                </p>
              )}
            </div>
          </div>

          <div className="flex items-center gap-3">
            {projects.length > 0 && (
              <div className="hidden md:flex items-center gap-2 rounded-xl border border-ink-900/15 dark:border-ivory-100/15 bg-ivory-100 dark:bg-plum-850 px-2.5 py-1.5 text-xs">
                <FolderKanban className="h-3.5 w-3.5 text-champagne-500 dark:text-champagne-400 shrink-0" />
                <select
                  aria-label="Active Project"
                  value={activeProjectId || ''}
                  onChange={(e) => selectProject(Number(e.target.value))}
                  className="bg-transparent font-medium text-ink-900 dark:text-ivory-100 focus:outline-none max-w-[180px] truncate"
                >
                  {projects.map((p) => (
                    <option key={p.id} value={p.id} className="bg-ivory-50 dark:bg-plum-900">
                      {p.name}
                    </option>
                  ))}
                </select>
              </div>
            )}
            <ThemeToggle />

            {/* Notifications Bell & Dropdown Panel */}
            <div className="relative">
              <button
                type="button"
                aria-label="Notifications"
                onClick={() => {
                  setNotifOpen((o) => !o);
                  if (!notifOpen) loadNotifications();
                }}
                className="relative rounded-xl border border-ink-900/15 dark:border-ivory-100/15 bg-ivory-50 dark:bg-plum-850 p-2 text-ink-700 dark:text-ivory-100 hover:border-champagne-400 transition-colors"
              >
                <Bell className="h-4 w-4" />
                {unreadCount > 0 && (
                  <span className="absolute -top-1 -right-1 h-4 min-w-[16px] px-1 rounded-full bg-champagne-400 text-plum-900 text-[10px] font-bold flex items-center justify-center">
                    {unreadCount > 9 ? '9+' : unreadCount}
                  </span>
                )}
              </button>

              {notifOpen && (
                <div className="absolute right-0 mt-2 w-80 sm:w-96 rounded-2xl border border-ink-900/15 dark:border-ivory-100/15 bg-ivory-50 dark:bg-plum-850 shadow-elevated z-50 overflow-hidden">
                  <div className="px-4 py-3 border-b border-ink-900/10 dark:border-ivory-100/10 flex items-center justify-between">
                    <span className="font-display text-xs font-bold uppercase tracking-wider">
                      Notifications ({unreadCount} unread)
                    </span>
                    <div className="flex items-center gap-2 text-[11px]">
                      {unreadCount > 0 && (
                        <button
                          type="button"
                          onClick={async () => {
                            await notificationService.markAllRead();
                            loadNotifications();
                          }}
                          className="inline-flex items-center gap-1 text-plum-500 dark:text-champagne-400 hover:underline"
                        >
                          <CheckCheck className="h-3.5 w-3.5" />
                          Read all
                        </button>
                      )}
                      {notifications.length > 0 && (
                        <button
                          type="button"
                          onClick={async () => {
                            await notificationService.clearAll();
                            loadNotifications();
                          }}
                          className="inline-flex items-center gap-1 text-status-error hover:underline"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                          Clear
                        </button>
                      )}
                    </div>
                  </div>
                  <div className="max-h-80 overflow-y-auto divide-y divide-ink-900/10 dark:divide-ivory-100/10">
                    {notifications.length === 0 ? (
                      <p className="p-6 text-center text-xs text-ink-500 dark:text-ink-400">
                        No notifications yet.
                      </p>
                    ) : (
                      notifications.map((n) => (
                        <div
                          key={n.id}
                          onClick={async () => {
                            if (!n.is_read) {
                              await notificationService.markRead(n.id);
                              loadNotifications();
                            }
                          }}
                          className={`cursor-pointer p-3.5 text-xs space-y-1 hover:bg-ivory-200/50 dark:hover:bg-plum-800/70 ${
                            !n.is_read ? 'bg-champagne-400/10' : ''
                          }`}
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-bold text-ink-900 dark:text-ivory-100 flex items-center gap-1.5">
                              {!n.is_read && <span className="h-2 w-2 rounded-full bg-champagne-400 shrink-0" />}
                              {n.title}
                            </span>
                            <span className="rounded-full bg-ivory-200 dark:bg-plum-900 px-2 py-0.5 text-[10px] uppercase text-ink-500 dark:text-ink-400">
                              {n.category}
                            </span>
                          </div>
                          {n.message && (
                            <p className="text-[11px] text-ink-500 dark:text-ink-400">{n.message}</p>
                          )}
                          <p className="text-[10px] text-ink-500 dark:text-ink-400">
                            {new Date(n.created_at).toLocaleString()}
                          </p>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              )}
            </div>

            <button
              type="button"
              onClick={() => navigate('/analyst')}
              className="brand-gradient-btn hidden sm:inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-semibold"
            >
              <Bot className="h-3.5 w-3.5 text-champagne-200" />
              Ask AI Analyst
            </button>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 w-full">
          {children}
        </main>
      </div>
    </div>
  );
}
