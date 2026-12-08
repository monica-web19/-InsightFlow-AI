import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { useAuth } from '../hooks/useAuth';
import { workspaceService } from '../services/workspaceService';

const ACTIVE_PROJECT_KEY = 'insightflow_active_project_id';

const ProjectContext = createContext(null);

export function ProjectProvider({ children }) {
  const { user } = useAuth();
  const [workspaces, setWorkspaces] = useState([]);
  const [projects, setProjects] = useState([]);
  const [activeProjectId, setActiveProjectId] = useState(() => {
    const saved = localStorage.getItem(ACTIVE_PROJECT_KEY);
    return saved ? Number(saved) : null;
  });
  const [loading, setLoading] = useState(false);

  const refreshAll = useCallback(async () => {
    if (!user) {
      setWorkspaces([]);
      setProjects([]);
      return;
    }
    setLoading(true);
    try {
      const [wsList, projList] = await Promise.all([
        workspaceService.getWorkspaces(),
        workspaceService.getProjects({ sortBy: 'recent' }),
      ]);
      setWorkspaces(wsList || []);
      setProjects(projList || []);

      if (projList && projList.length > 0) {
        const exists = projList.some((p) => p.id === activeProjectId);
        if (!exists) {
          setActiveProjectId(projList[0].id);
          localStorage.setItem(ACTIVE_PROJECT_KEY, String(projList[0].id));
        }
      } else {
        setActiveProjectId(null);
        localStorage.removeItem(ACTIVE_PROJECT_KEY);
      }
    } catch {
      // Handled by individual pages
    } finally {
      setLoading(false);
    }
  }, [user, activeProjectId]);

  useEffect(() => {
    refreshAll();
  }, [refreshAll]);

  const selectProject = useCallback((projectId) => {
    const num = projectId ? Number(projectId) : null;
    setActiveProjectId(num);
    if (num) {
      localStorage.setItem(ACTIVE_PROJECT_KEY, String(num));
    } else {
      localStorage.removeItem(ACTIVE_PROJECT_KEY);
    }
  }, []);

  const activeProject = projects.find((p) => p.id === activeProjectId) || null;

  return (
    <ProjectContext.Provider
      value={{
        workspaces,
        projects,
        activeProjectId,
        activeProject,
        loading,
        selectProject,
        refreshAll,
      }}
    >
      {children}
    </ProjectContext.Provider>
  );
}

export function useProject() {
  const ctx = useContext(ProjectContext);
  if (!ctx) {
    throw new Error('useProject must be used inside ProjectProvider');
  }
  return ctx;
}
