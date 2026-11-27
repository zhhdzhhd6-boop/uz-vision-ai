import { useEffect, useMemo } from "react";
import { useSearchParams } from "react-router-dom";
import { api } from "../api";
import { useAsync } from "../hooks";
import type { ProjectCard } from "../types";

export function useProjectChoice() {
  const [params, setParams] = useSearchParams();
  const projects = useAsync(() => api.listProjects(), []);
  const list = projects.data ?? [];
  const requestedId = params.get("project") ?? "";
  const selected = useMemo(
    () => list.find((project) => project.id === requestedId) ?? list[0] ?? null,
    [list, requestedId],
  );
  const selectedId = selected?.id ?? "";

  useEffect(() => {
    if (!requestedId && selected) {
      const next = new URLSearchParams(params);
      next.set("project", selected.id);
      setParams(next, { replace: true });
    }
  }, [requestedId, selected, params, setParams]);

  const choose = (id: string) => {
    const next = new URLSearchParams(params);
    next.set("project", id);
    setParams(next, { replace: true });
  };

  return {
    projects: list,
    loading: projects.loading,
    error: projects.error,
    reload: projects.reload,
    selected,
    selectedId,
    choose,
  };
}

export type ProjectChoice = ReturnType<typeof useProjectChoice>;

export function ProjectSelect({ choice }: { choice: ProjectChoice }) {
  if (choice.projects.length === 0) return null;
  return (
    <label className="flex items-center gap-2">
      <span className="text-[11px] font-medium uppercase tracking-wider text-slate-500">Loyiha</span>
      <select
        className="input !w-auto min-w-[190px] !py-1.5 text-xs"
        value={choice.selectedId}
        onChange={(event) => choice.choose(event.target.value)}
      >
        {choice.projects.map((project: ProjectCard) => (
          <option key={project.id} value={project.id}>
            {project.title}
          </option>
        ))}
      </select>
    </label>
  );
}
