import { useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, formatDate } from "../api";
import { useAsync } from "../hooks";
import EmptyState, { ErrorBox, Spinner } from "../components/EmptyState";
import Icon from "../components/Icon";
import PageHeader from "../components/PageHeader";
import { ProgressBar, StatusBadge } from "../components/Status";

const FILTERS = [
  { value: "all", label: "Barchasi" },
  { value: "running", label: "Ishlamoqda" },
  { value: "waiting_for_free_quota", label: "Kvota kutayotgan" },
  { value: "completed", label: "Yakunlangan" },
  { value: "failed", label: "Xato" },
  { value: "draft", label: "Qoralama" },
];

export default function History() {
  const navigate = useNavigate();
  const projects = useAsync(() => api.listProjects(), []);
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState("all");
  const [busy, setBusy] = useState<string | null>(null);

  const list = projects.data ?? [];
  const filtered = useMemo(
    () =>
      list.filter((project) => {
        const matchesFilter = filter === "all" || project.status === filter;
        const text = `${project.title} ${project.idea}`.toLowerCase();
        return matchesFilter && text.includes(query.trim().toLowerCase());
      }),
    [list, filter, query],
  );

  const remove = async (id: string, title: string) => {
    if (!confirm(`"${title}" loyihasi butunlay o'chirilsinmi? Bu amalni qaytarib bo'lmaydi.`)) return;
    setBusy(id);
    try {
      await api.deleteProject(id);
      projects.reload();
    } catch (err) {
      alert(err instanceof Error ? err.message : "O'chirishda xatolik");
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Arxiv"
        title="Loyihalar tarixi"
        description="Barcha loyihalar, ularning holati va ish oqimi progressi. Qidirish va filtrlash orqali kerakli loyihani toping."
        actions={
          <Link to="/new" className="btn btn-primary">
            <Icon name="plus" size={15} />
            Yangi loyiha
          </Link>
        }
      />

      <div className="flex flex-wrap items-center gap-3">
        <div className="relative min-w-[220px] flex-1">
          <Icon
            name="spark"
            size={14}
            className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-500"
          />
          <input
            className="input !pl-9"
            placeholder="Nom yoki g'oya bo'yicha qidirish..."
            value={query}
            onChange={(event) => setQuery(event.target.value)}
          />
        </div>
        <div className="flex flex-wrap gap-1.5">
          {FILTERS.map((item) => (
            <button
              key={item.value}
              type="button"
              className={`chip ${filter === item.value ? "!border-accent/60 !bg-accent/15 !text-white" : ""}`}
              onClick={() => setFilter(item.value)}
            >
              {item.label}
            </button>
          ))}
        </div>
      </div>

      {projects.loading && <Spinner label="Loyihalar yuklanmoqda" />}
      {projects.error && <ErrorBox message={projects.error} retry={projects.reload} />}

      {!projects.loading && !projects.error && filtered.length === 0 && (
        <EmptyState
          icon="history"
          title={list.length === 0 ? "Hozircha loyiha yo'q" : "Filtrga mos loyiha topilmadi"}
          description={
            list.length === 0
              ? "Birinchi g'oyangizni kiriting — Supreme Director brif va rejalashtirishni avtomatik boshlaydi."
              : "Qidiruv yoki status filtrini o'zgartirib ko'ring."
          }
          action={
            list.length === 0 ? (
              <Link to="/new" className="btn btn-primary">
                Loyiha yaratish
              </Link>
            ) : undefined
          }
        />
      )}

      <div className="grid gap-3">
        {filtered.map((project) => (
          <div
            key={project.id}
            className="panel flex flex-wrap items-center gap-4 px-5 py-4 transition hover:border-accent/40"
          >
            <button
              type="button"
              className="min-w-0 flex-1 text-left"
              onClick={() => navigate(`/projects/${project.id}`)}
            >
              <div className="flex flex-wrap items-center gap-2">
                <p className="truncate text-sm font-medium text-slate-100">{project.title}</p>
                <StatusBadge status={project.status} />
                <span className="chip !py-0.5 text-[10px]">{project.content_type}</span>
                <span className="chip !py-0.5 text-[10px]">{project.aspect_ratio}</span>
              </div>
              <p className="mt-1 line-clamp-1 text-xs text-slate-500">{project.idea}</p>
              <div className="mt-3 flex max-w-xl items-center gap-3">
                <ProgressBar value={project.stages_completed} total={project.stages_total} />
                <span className="mono text-[11px] text-slate-500">
                  {project.stages_completed}/{project.stages_total}
                </span>
              </div>
            </button>
            <div className="flex items-center gap-3">
              <div className="text-right">
                <p className="text-[10px] uppercase tracking-wider text-slate-600">Yangilangan</p>
                <p className="text-[11px] text-slate-500">{formatDate(project.updated_at)}</p>
              </div>
              <Link to={`/projects/${project.id}`} className="btn !px-2.5 !py-1.5" title="Ochish">
                <Icon name="chevron" size={15} />
              </Link>
              <button
                type="button"
                className="btn btn-danger !px-2.5 !py-1.5"
                title="O'chirish"
                disabled={busy === project.id}
                onClick={() => remove(project.id, project.title)}
              >
                <Icon name="x" size={14} />
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
