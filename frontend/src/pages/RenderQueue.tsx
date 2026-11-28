import { useState } from "react";
import { Link } from "react-router-dom";
import { api, formatDate } from "../api";
import { useAsync } from "../hooks";
import EmptyState, { ErrorBox, Spinner } from "../components/EmptyState";
import Icon from "../components/Icon";
import PageHeader from "../components/PageHeader";
import { ProgressBar, StatusBadge } from "../components/Status";

const RENDER_START = 8;

function queueState(completed: number): { label: string; className: string } {
  if (completed >= 11) return { label: "Eksport qilingan", className: "text-mint" };
  if (completed >= 10) return { label: "Eksportga tayyor", className: "text-accent-soft" };
  if (completed >= RENDER_START) return { label: "Montaj bosqichida", className: "text-amber" };
  return { label: "Navbatda emas", className: "text-slate-500" };
}

export default function RenderQueue() {
  const projects = useAsync(() => api.listProjects(), []);
  const [busy, setBusy] = useState<string | null>(null);

  const list = [...(projects.data ?? [])].sort((a, b) => b.stages_completed - a.stages_completed);
  const ready = list.filter((project) => project.stages_completed >= 10).length;
  const editing = list.filter(
    (project) => project.stages_completed >= RENDER_START && project.stages_completed < 10,
  ).length;

  const retry = async (id: string, title: string) => {
    if (!confirm(`"${title}" loyihasi uchun yakuniy eksport qayta navbatga qo'yilsinmi?`)) return;
    setBusy(id);
    try {
      await api.retryStage(id, "FINAL_EXPORT");
      projects.reload();
    } catch (err) {
      alert(err instanceof Error ? err.message : "Amal bajarilmadi");
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Ishlab chiqarish"
        title="Render navbati"
        description="Montaj, sifat nazorati va yakuniy eksport holati. Render faqat barcha oldingi bosqichlar va bepul provayderlar tayyor bo'lganda ishga tushadi."
        actions={
          <button className="btn" onClick={projects.reload}>
            <Icon name="refresh" size={14} />
            Yangilash
          </button>
        }
      />

      <div className="grid gap-3 sm:grid-cols-3">
        <Stat label="Eksportga tayyor" value={String(ready)} hint="Yakuniy bosqichga yetgan" />
        <Stat label="Montajda" value={String(editing)} hint="Post-production bosqichida" />
        <Stat label="Jami loyiha" value={String(list.length)} hint="Navbatdagi barcha ishlar" />
      </div>

      <div className="flex items-start gap-2 rounded-xl border border-amber/30 bg-amber/[0.06] px-4 py-3 text-xs leading-relaxed text-amber">
        <Icon name="alert" size={15} className="mt-0.5 shrink-0" />
        <p>
          Yakuniy render ffmpeg bilan deterministik bajariladi: rasmlardan Ken Burns video, edge-tts
          narratsiyasi va montaj. Bu AI video generatsiyasi emas. Bepul rasm provayderi bo'lmasa,
          vazifa halol xabar bilan to'xtaydi va progress saqlanadi. Hech qanday pullik render avtomatik
          boshlanmaydi.
        </p>
      </div>

      {projects.loading && <Spinner label="Render navbati yuklanmoqda" />}
      {projects.error && <ErrorBox message={projects.error} retry={projects.reload} />}

      {!projects.loading && !projects.error && list.length === 0 && (
        <EmptyState
          icon="render"
          title="Render navbati bo'sh"
          description="Loyiha yaratib, ish oqimini boshlang. Post-production bosqichlari avtomatik navbatga tushadi."
          action={
            <Link to="/new" className="btn btn-primary">
              Yangi loyiha
            </Link>
          }
        />
      )}

      <div className="space-y-2">
        {list.map((project) => {
          const state = queueState(project.stages_completed);
          return (
            <div key={project.id} className="panel flex flex-wrap items-center gap-4 px-5 py-4">
              <span
                className={`flex h-9 w-9 items-center justify-center rounded-lg border border-ink-600 bg-ink-800 ${
                  project.stages_completed >= RENDER_START ? "text-accent-soft" : "text-slate-500"
                }`}
              >
                <Icon name="render" size={17} />
              </span>
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <Link to={`/projects/${project.id}`} className="truncate text-sm font-medium text-slate-100">
                    {project.title}
                  </Link>
                  <StatusBadge status={project.status} />
                  <span className={`text-[10px] font-semibold uppercase tracking-wide ${state.className}`}>
                    {state.label}
                  </span>
                </div>
                <div className="mt-2 flex max-w-lg items-center gap-3">
                  <ProgressBar value={project.stages_completed} total={project.stages_total} />
                  <span className="mono text-[11px] text-slate-500">
                    {project.stages_completed}/{project.stages_total}
                  </span>
                </div>
              </div>
              <div className="hidden text-right sm:block">
                <p className="text-[10px] uppercase tracking-wider text-slate-600">Yangilangan</p>
                <p className="text-[11px] text-slate-500">{formatDate(project.updated_at)}</p>
              </div>
              <div className="flex items-center gap-2">
                <Link to={`/projects/${project.id}`} className="btn !px-2.5 !py-1.5" title="Ish maydoni">
                  <Icon name="chevron" size={15} />
                </Link>
                <button
                  className="btn !px-2.5 !py-1.5"
                  title="Yakuniy eksportni qayta navbatga qo'yish"
                  disabled={busy === project.id}
                  onClick={() => retry(project.id, project.title)}
                >
                  <Icon name="refresh" size={14} />
                </button>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

function Stat({ label, value, hint }: { label: string; value: string; hint: string }) {
  return (
    <div className="panel panel-pad">
      <p className="text-[11px] uppercase tracking-wider text-slate-500">{label}</p>
      <p className="mono mt-1.5 text-xl font-semibold text-white">{value}</p>
      <p className="mt-1 text-[11px] text-slate-500">{hint}</p>
    </div>
  );
}
