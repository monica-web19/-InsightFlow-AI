import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  ArrowRight,
  Calendar,
  Clock,
  Database,
  Edit3,
  FileText,
  FolderKanban,
  FolderPlus,
  Layers,
  MessageSquare,
  Plus,
  Search,
  Sparkles,
  Trash2,
  X,
} from 'lucide-react';
import { DashboardLayout } from '../layouts/DashboardLayout';
import { useProject } from '../context/ProjectContext';
import { workspaceService } from '../services/workspaceService';
import { extractErrorMessage } from '../services/api';

function formatDate(iso) {
  if (!iso) return '—';
  return new Date(iso).toLocaleDateString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  });
}

function formatRelative(iso) {
  if (!iso) return '';
  const diff = Date.now() - new Date(iso).getTime();
  const mins = Math.max(1, Math.floor(diff / 60000));
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  return `${Math.floor(hrs / 24)}d ago`;
}

export function WorkspacesPage() {
  const navigate = useNavigate();
  const { workspaces, projects, selectProject, refreshAll } = useProject();

  const [selectedWsId, setSelectedWsId] = useState('all');
  const [sortBy, setSortBy] = useState('recent');
  const [search, setSearch] = useState('');
  const [filteredProjects, setFilteredProjects] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  // Modals
  const [wsModal, setWsModal] = useState(null); // { mode: 'create'|'edit', data }
  const [wsForm, setWsForm] = useState({ name: '', description: '' });

  const [projModal, setProjModal] = useState(null); // { mode: 'create'|'edit', data }
  const [projForm, setProjForm] = useState({
    workspace_id: '',
    name: '',
    description: '',
    category: 'Hybrid RAG',
  });

  const [confirmDelete, setConfirmDelete] = useState(null); // { type: 'workspace'|'project', id, name }
  const [saving, setSaving] = useState(false);

  const loadProjects = useCallback(async () => {
    setLoading(true);
    try {
      const list = await workspaceService.getProjects({
        workspaceId: selectedWsId === 'all' ? null : Number(selectedWsId),
        sortBy,
        search,
      });
      setFilteredProjects(list);
      setError('');
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to load projects.'));
    } finally {
      setLoading(false);
    }
  }, [selectedWsId, sortBy, search]);

  useEffect(() => {
    loadProjects();
  }, [loadProjects]);

  const recentProjects = [...projects]
    .sort((a, b) => new Date(b.last_accessed_at) - new Date(a.last_accessed_at))
    .slice(0, 4);

  const handleOpenProject = (projectId) => {
    selectProject(projectId);
    navigate(`/projects/${projectId}`);
  };

  const openCreateWorkspace = () => {
    setWsForm({ name: '', description: '' });
    setWsModal({ mode: 'create' });
  };

  const openEditWorkspace = (ws) => {
    setWsForm({ name: ws.name, description: ws.description || '' });
    setWsModal({ mode: 'edit', data: ws });
  };

  const handleSaveWorkspace = async (e) => {
    e.preventDefault();
    if (!wsForm.name.trim()) return;
    setSaving(true);
    try {
      if (wsModal.mode === 'create') {
        const created = await workspaceService.createWorkspace(wsForm);
        setSelectedWsId(String(created.id));
        setNotice(`Workspace "${created.name}" created.`);
      } else {
        await workspaceService.updateWorkspace(wsModal.data.id, wsForm);
        setNotice(`Workspace renamed to "${wsForm.name}".`);
      }
      setWsModal(null);
      await refreshAll();
      await loadProjects();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const openCreateProject = () => {
    const defaultWs =
      selectedWsId !== 'all'
        ? selectedWsId
        : workspaces[0]?.id
        ? String(workspaces[0].id)
        : '';
    setProjForm({
      workspace_id: defaultWs,
      name: '',
      description: '',
      category: 'Hybrid RAG',
    });
    setProjModal({ mode: 'create' });
  };

  const openEditProject = (proj) => {
    setProjForm({
      workspace_id: String(proj.workspace_id || workspaces[0]?.id || ''),
      name: proj.name,
      description: proj.description || '',
      category: proj.category || 'General Analytics',
    });
    setProjModal({ mode: 'edit', data: proj });
  };

  const handleSaveProject = async (e) => {
    e.preventDefault();
    if (!projForm.name.trim() || !projForm.workspace_id) return;
    setSaving(true);
    try {
      if (projModal.mode === 'create') {
        const created = await workspaceService.createProject({
          ...projForm,
          workspace_id: Number(projForm.workspace_id),
        });
        selectProject(created.id);
        setNotice(`Project "${created.name}" created.`);
      } else {
        await workspaceService.updateProject(projModal.data.id, {
          ...projForm,
          workspace_id: Number(projForm.workspace_id),
        });
        setNotice(`Project "${projForm.name}" updated.`);
      }
      setProjModal(null);
      await refreshAll();
      await loadProjects();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const handleConfirmDelete = async () => {
    if (!confirmDelete) return;
    setSaving(true);
    try {
      if (confirmDelete.type === 'workspace') {
        await workspaceService.deleteWorkspace(confirmDelete.id);
        if (selectedWsId === String(confirmDelete.id)) setSelectedWsId('all');
        setNotice(`Workspace "${confirmDelete.name}" deleted.`);
      } else {
        await workspaceService.deleteProject(confirmDelete.id);
        setNotice(`Project "${confirmDelete.name}" deleted.`);
      }
      setConfirmDelete(null);
      await refreshAll();
      await loadProjects();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  return (
    <DashboardLayout
      title="Workspaces & Projects"
      subtitle="Organize isolated analytics projects with dedicated datasets, AI chats, documents, charts, and reports"
    >
      <div className="space-y-7">
        {error && (
          <div className="rounded-xl border border-status-error/30 bg-status-error/10 px-4 py-3 text-sm text-status-error dark:text-status-error flex items-center justify-between">
            <span>{error}</span>
            <button type="button" onClick={() => setError('')}>
              <X className="h-4 w-4" />
            </button>
          </div>
        )}
        {notice && (
          <div className="rounded-xl border border-status-success/30 bg-status-success/10 px-4 py-3 text-sm text-status-success dark:text-status-success flex items-center justify-between">
            <span>{notice}</span>
            <button type="button" onClick={() => setNotice('')}>
              <X className="h-4 w-4" />
            </button>
          </div>
        )}

        {/* Top Action Bar */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="flex flex-wrap items-center gap-3">
            <button
              type="button"
              onClick={openCreateWorkspace}
              className="inline-flex items-center gap-2 rounded-xl border border-plum-500/30 bg-plum-500/10 px-4 py-2.5 text-xs font-semibold text-plum-900 dark:text-champagne-300 hover:bg-plum-500/20"
            >
              <FolderPlus className="h-4 w-4" />
              New Workspace
            </button>
            <button
              type="button"
              disabled={workspaces.length === 0}
              onClick={openCreateProject}
              className="brand-gradient-btn inline-flex items-center gap-2 rounded-xl px-4 py-2.5 text-xs font-semibold disabled:opacity-50"
            >
              <Plus className="h-4 w-4" />
              New Project
            </button>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <div className="relative">
              <Search className="h-3.5 w-3.5 absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search projects..."
                className="rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-900 pl-8 pr-3 py-2 text-xs"
              />
            </div>
            <select
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value)}
              className="rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-900 px-3 py-2 text-xs"
            >
              <option value="recent">Recently Accessed</option>
              <option value="created">Newest Created</option>
              <option value="name">Name (A-Z)</option>
            </select>
          </div>
        </div>

        {/* Workspaces Strip */}
        <section className="space-y-3">
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
            <Layers className="h-3.5 w-3.5 text-plum-500" />
            <span>Your Workspaces ({workspaces.length})</span>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <button
              type="button"
              onClick={() => setSelectedWsId('all')}
              className={`text-left glass-card p-4 border transition-all ${
                selectedWsId === 'all'
                  ? 'border-plum-500 bg-plum-500/10'
                  : 'hover:border-plum-500/40'
              }`}
            >
              <p className="text-sm font-bold text-slate-900 dark:text-white">All Workspaces</p>
              <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
                {projects.length} total project(s)
              </p>
            </button>

            {workspaces.map((ws) => (
              <div
                key={ws.id}
                onClick={() => setSelectedWsId(String(ws.id))}
                className={`cursor-pointer glass-card p-4 border transition-all flex flex-col justify-between gap-2 ${
                  selectedWsId === String(ws.id)
                    ? 'border-plum-500 bg-plum-500/10'
                    : 'hover:border-plum-500/40'
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <p className="truncate text-sm font-bold text-slate-900 dark:text-white">{ws.name}</p>
                    <p className="text-xs text-slate-500 dark:text-slate-400 line-clamp-1 mt-0.5">
                      {ws.description || 'Analytics workspace'}
                    </p>
                  </div>
                  <div
                    className="flex items-center gap-1 shrink-0"
                    onClick={(e) => e.stopPropagation()}
                  >
                    <button
                      type="button"
                      onClick={() => openEditWorkspace(ws)}
                      title="Rename workspace"
                      className="p-1 rounded-lg text-slate-400 hover:text-plum-500 hover:bg-plum-500/10"
                    >
                      <Edit3 className="h-3.5 w-3.5" />
                    </button>
                    <button
                      type="button"
                      onClick={() => setConfirmDelete({ type: 'workspace', id: ws.id, name: ws.name })}
                      title="Delete workspace"
                      className="p-1 rounded-lg text-slate-400 hover:text-status-error hover:bg-status-error/10"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
                <div className="flex items-center justify-between text-[11px] text-slate-500 dark:text-slate-400">
                  <span>{ws.project_count} project(s)</span>
                  <span>Created {formatDate(ws.created_at)}</span>
                </div>
              </div>
            ))}
          </div>
        </section>

        {/* Recently Accessed Projects */}
        {recentProjects.length > 0 && (
          <section className="space-y-3">
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              <Clock className="h-3.5 w-3.5 text-champagne-500" />
              <span>Recently Accessed Projects</span>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-4">
              {recentProjects.map((proj) => (
                <div
                  key={`recent-${proj.id}`}
                  onClick={() => handleOpenProject(proj.id)}
                  className="cursor-pointer glass-card p-4 hover:border-champagne-400/50 hover:-translate-y-0.5 transition-all space-y-2"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="rounded-full bg-champagne-400/15 px-2.5 py-0.5 text-[10px] font-semibold text-champagne-600 dark:text-champagne-300 truncate">
                      {proj.workspace_name || 'Workspace'}
                    </span>
                    <span className="text-[10px] text-slate-400 shrink-0">
                      {formatRelative(proj.last_accessed_at)}
                    </span>
                  </div>
                  <p className="text-sm font-bold text-slate-900 dark:text-white truncate">{proj.name}</p>
                  <div className="flex items-center justify-between text-[11px] text-slate-500 dark:text-slate-400">
                    <span>{proj.dataset_count} datasets • {proj.conversation_count} chats</span>
                    <ArrowRight className="h-3.5 w-3.5 text-champagne-500" />
                  </div>
                </div>
              ))}
            </div>
          </section>
        )}

        {/* Projects Grid */}
        <section className="space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              <FolderKanban className="h-3.5 w-3.5 text-plum-500" />
              <span>Projects ({filteredProjects.length})</span>
            </div>
          </div>

          {loading ? (
            <div className="glass-card p-10 text-center text-sm text-slate-500">Loading projects...</div>
          ) : filteredProjects.length === 0 ? (
            <div className="glass-card p-10 text-center space-y-3">
              <Sparkles className="h-8 w-8 text-plum-500 mx-auto" />
              <p className="text-sm font-semibold text-slate-900 dark:text-white">No projects found</p>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Create a new project inside a workspace to start uploading datasets and running AI analysis.
              </p>
              <button
                type="button"
                onClick={openCreateProject}
                className="brand-gradient-btn inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-semibold"
              >
                <Plus className="h-4 w-4" />
                Create First Project
              </button>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
              {filteredProjects.map((proj) => (
                <div key={proj.id} className="glass-card p-5 flex flex-col justify-between gap-4 hover:border-plum-500/40">
                  <div className="space-y-2.5">
                    <div className="flex items-start justify-between gap-2">
                      <span className="rounded-full bg-plum-500/15 px-2.5 py-0.5 text-[11px] font-semibold text-plum-500 dark:text-champagne-300">
                        {proj.category}
                      </span>
                      <div className="flex items-center gap-1">
                        <button
                          type="button"
                          onClick={() => openEditProject(proj)}
                          title="Rename or edit project"
                          className="p-1.5 rounded-lg text-slate-400 hover:text-plum-500 hover:bg-plum-500/10"
                        >
                          <Edit3 className="h-3.5 w-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => setConfirmDelete({ type: 'project', id: proj.id, name: proj.name })}
                          title="Delete project"
                          className="p-1.5 rounded-lg text-slate-400 hover:text-status-error hover:bg-status-error/10"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>

                    <div>
                      <h3 className="font-display text-base font-bold text-slate-900 dark:text-white">
                        {proj.name}
                      </h3>
                      <p className="text-[11px] text-champagne-600 dark:text-champagne-400 font-medium mt-0.5">
                        {proj.workspace_name || 'Workspace'}
                      </p>
                    </div>

                    <p className="text-xs text-slate-600 dark:text-slate-300 line-clamp-2">
                      {proj.description || 'No project description provided.'}
                    </p>
                  </div>

                  <div className="space-y-3 pt-2 border-t border-slate-200/70 dark:border-white/10">
                    <div className="grid grid-cols-3 gap-2 text-[11px] text-slate-500 dark:text-slate-400">
                      <span className="flex items-center gap-1">
                        <Database className="h-3 w-3 text-champagne-500" />
                        {proj.dataset_count} data
                      </span>
                      <span className="flex items-center gap-1">
                        <MessageSquare className="h-3 w-3 text-plum-500" />
                        {proj.conversation_count} chats
                      </span>
                      <span className="flex items-center gap-1">
                        <FileText className="h-3 w-3 text-status-success" />
                        {proj.report_count} reports
                      </span>
                    </div>

                    <div className="flex items-center justify-between text-[11px] text-slate-400">
                      <span className="flex items-center gap-1">
                        <Calendar className="h-3 w-3" />
                        Created {formatDate(proj.created_at)}
                      </span>
                      <button
                        type="button"
                        onClick={() => handleOpenProject(proj.id)}
                        className="brand-gradient-btn inline-flex items-center gap-1.5 rounded-xl px-3.5 py-1.5 text-xs font-semibold"
                      >
                        Open Project
                        <ArrowRight className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>

      {/* Workspace Create/Edit Modal */}
      {wsModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-plum-950/75 backdrop-blur-sm p-4">
          <div className="glass-panel w-full max-w-md p-6 border border-plum-500/30 shadow-2xl">
            <div className="flex items-center justify-between mb-4">
              <h3 className="font-display text-lg font-bold text-slate-900 dark:text-white">
                {wsModal.mode === 'create' ? 'Create Workspace' : 'Edit Workspace'}
              </h3>
              <button type="button" onClick={() => setWsModal(null)} className="p-1 text-slate-400 hover:text-white">
                <X className="h-5 w-5" />
              </button>
            </div>
            <form onSubmit={handleSaveWorkspace} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold mb-1">Workspace Name</label>
                <input
                  type="text"
                  required
                  minLength={2}
                  value={wsForm.name}
                  onChange={(e) => setWsForm((f) => ({ ...f, name: e.target.value }))}
                  placeholder="e.g., Revenue & Growth Operations"
                  className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-950 px-3.5 py-2.5 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Description</label>
                <textarea
                  rows={3}
                  value={wsForm.description}
                  onChange={(e) => setWsForm((f) => ({ ...f, description: e.target.value }))}
                  placeholder="Purpose of this workspace..."
                  className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-950 px-3.5 py-2.5 text-sm"
                />
              </div>
              <button
                type="submit"
                disabled={saving}
                className="brand-gradient-btn w-full rounded-xl py-2.5 text-sm font-semibold"
              >
                {saving ? 'Saving...' : wsModal.mode === 'create' ? 'Create Workspace' : 'Save Changes'}
              </button>
            </form>
          </div>
        </div>
      )}

      {/* Project Create/Edit Modal */}
      {projModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-plum-950/75 backdrop-blur-sm p-4">
          <div className="glass-panel w-full max-w-md p-6 border border-plum-500/30 shadow-2xl">
            <div className="flex items-center justify-between mb-4">
              <h3 className="font-display text-lg font-bold text-slate-900 dark:text-white">
                {projModal.mode === 'create' ? 'Create Project' : 'Rename / Edit Project'}
              </h3>
              <button type="button" onClick={() => setProjModal(null)} className="p-1 text-slate-400 hover:text-white">
                <X className="h-5 w-5" />
              </button>
            </div>
            <form onSubmit={handleSaveProject} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold mb-1">Workspace</label>
                <select
                  required
                  value={projForm.workspace_id}
                  onChange={(e) => setProjForm((f) => ({ ...f, workspace_id: e.target.value }))}
                  className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-950 px-3.5 py-2.5 text-sm"
                >
                  {workspaces.map((ws) => (
                    <option key={ws.id} value={ws.id}>
                      {ws.name}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Project Name</label>
                <input
                  type="text"
                  required
                  minLength={2}
                  value={projForm.name}
                  onChange={(e) => setProjForm((f) => ({ ...f, name: e.target.value }))}
                  placeholder="e.g., Q4 Regional Sales Analysis"
                  className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-950 px-3.5 py-2.5 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Category</label>
                <select
                  value={projForm.category}
                  onChange={(e) => setProjForm((f) => ({ ...f, category: e.target.value }))}
                  className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-950 px-3.5 py-2.5 text-sm"
                >
                  <option value="Hybrid RAG">Hybrid RAG</option>
                  <option value="General Analytics">General Analytics</option>
                  <option value="ML Prediction">ML Prediction</option>
                  <option value="Document Intelligence">Document Intelligence</option>
                  <option value="Visual Analytics">Visual Analytics</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Description</label>
                <textarea
                  rows={3}
                  value={projForm.description}
                  onChange={(e) => setProjForm((f) => ({ ...f, description: e.target.value }))}
                  placeholder="Describe datasets and analytical objectives..."
                  className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-950 px-3.5 py-2.5 text-sm"
                />
              </div>
              <button
                type="submit"
                disabled={saving}
                className="brand-gradient-btn w-full rounded-xl py-2.5 text-sm font-semibold"
              >
                {saving ? 'Saving...' : projModal.mode === 'create' ? 'Create Project' : 'Save Project'}
              </button>
            </form>
          </div>
        </div>
      )}

      {/* Delete Confirmation Modal */}
      {confirmDelete && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-plum-950/75 backdrop-blur-sm p-4">
          <div className="glass-panel w-full max-w-md p-6 border border-status-error/40 shadow-2xl space-y-4">
            <h3 className="font-display text-lg font-bold text-slate-900 dark:text-white">
              Confirm {confirmDelete.type === 'workspace' ? 'Workspace' : 'Project'} Deletion
            </h3>
            <p className="text-sm text-slate-600 dark:text-slate-300">
              Are you sure you want to delete <span className="font-semibold">"{confirmDelete.name}"</span>?
              This will permanently remove all isolated datasets, AI conversations, documents, charts, ML runs, and reports inside it.
            </p>
            <div className="flex items-center justify-end gap-3">
              <button
                type="button"
                onClick={() => setConfirmDelete(null)}
                className="rounded-xl border border-slate-200 dark:border-white/10 px-4 py-2 text-xs font-semibold"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={saving}
                onClick={handleConfirmDelete}
                className="rounded-xl bg-status-error hover:bg-status-error text-white px-4 py-2 text-xs font-semibold"
              >
                {saving ? 'Deleting...' : 'Delete Permanently'}
              </button>
            </div>
          </div>
        </div>
      )}
    </DashboardLayout>
  );
}
