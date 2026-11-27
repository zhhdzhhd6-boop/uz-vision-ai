import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api";
import type { Artifacts, StageOutput, Workflow } from "../types";
import { useAsync } from "../hooks";
import EmptyState, { ErrorBox, Spinner } from "../components/EmptyState";
import Icon from "../components/Icon";
import PageHeader from "../components/PageHeader";
import { ModeBadge, StatusBadge } from "../components/Status";

export default function ScriptPage() {
  const { id = "" } = useParams();
  const [busy, setBusy] = useState(false);

  const workflow = useAsync<Workflow | null>(
    () => (id ? api.getWorkflow(id).catch(() => null) : Promise.resolve(null)),
    [id],
  );
  const artifacts = useAsync<Artifacts | null>(
    () => (id ? api.artifacts(id).catch(() => null) : Promise.resolve(null)),
    [id],
  );
  const stage = useAsync<StageOutput | null>(
    () => (id ? api.stage(id, "SCRIPT_GENERATION").catch(() => null) : Promise.resolve(null)),
    [id],
  );

  const step = workflow.data?.steps.find((item) => item.stage === "SCRIPT_GENERATION");
  const scenes = artifacts.data?.scenes ?? [];
  const status = stage.data?.status ?? step?.status ?? "pending";
  const note = typeof stage.data?.output?.note === "string" ? stage.data.output.note : null;

  const retry = async () => {
    if (!id) return;
    if (!confirm("Ssenariy va undan keyingi bosqichlar qayta ishga tushirilsinmi?")) return;
    setBusy(true);
    try {
      await api.retryStage(id, "SCRIPT_GENERATION");
      workflow.reload();
      artifacts.reload();
      stage.reload();
    } catch (err) {
      alert(err instanceof Error ? err.message : "Qayta ishga tushirishda xatolik");
    } finally {
      setBusy(false);
    }
  };

  if (workflow.loading) return <Spinner label="Ssenariy yuklanmoqda" />;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Kreativ"
        title={workflow.data?.project.title ?? "Ssenariy"}
        description="Sahnalar, narratsiya va dialoglar. Ssenariy rejim belgisi bilan ko'rsatiladi: offline shablon real AI hisoblanmaydi."
        actions={
          <>
            <Link to={id ? `/projects/${id}` : "/"} className="btn">
              <Icon name="arrowLeft" size={14} />
              Ish maydoni
            </Link>
            <button className="btn btn-primary" onClick={retry} disabled={busy || !id}>
              <Icon name="refresh" size={14} />
              Qayta yozish
            </button>
          </>
        }
      />

      {!id && <ErrorBox message="Loyiha identifikatori topilmadi." />}
      {workflow.error && <ErrorBox message={workflow.error} retry={workflow.reload} />}
      {artifacts.error && <ErrorBox message={artifacts.error} retry={artifacts.reload} />}

      <div className="flex flex-wrap items-center gap-2">
        <StatusBadge status={status} />
        <ModeBadge mode={stage.data?.mode ?? step?.mode} />
        {stage.data?.provider && <span className="chip !py-0.5 text-[10px]">{stage.data.provider}</span>}
        {stage.data?.model && <span className="mono text-[10px] text-slate-500">{stage.data.model}</span>}
        <span className="chip !py-0.5 text-[10px]">{scenes.length} sahna</span>
      </div>

      {stage.data?.error && <ErrorBox message={stage.data.error} />}
      {note && (
        <p className="rounded-lg border border-amber/25 bg-amber/[0.05] px-3 py-2 text-[11px] leading-relaxed text-amber">
          {note}
        </p>
      )}

      {artifacts.loading && <Spinner label="Sahnalar yuklanmoqda" />}

      {!artifacts.loading && scenes.length === 0 && (
        <EmptyState
          icon="timeline"
          title="Ssenariy hali tayyor emas"
          description="Ssenariy bosqichi tugagach sahnalar shu yerda paydo bo'ladi. Ish oqimini ish maydonidan boshqaring."
          action={
            id ? (
              <Link to={`/projects/${id}`} className="btn btn-primary">
                Ish maydoniga o'tish
              </Link>
            ) : undefined
          }
        />
      )}

      <div className="space-y-3">
        {scenes.map((scene) => (
          <article key={scene.id} className="panel panel-pad">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <span className="mono flex h-6 w-6 items-center justify-center rounded border border-ink-600 text-[11px] text-slate-500">
                  {scene.index + 1}
                </span>
                <h2 className="text-sm font-semibold text-slate-100">{scene.title}</h2>
              </div>
              <span className="mono text-[11px] text-slate-500">{scene.duration_seconds}s</span>
            </div>
            {scene.description && (
              <p className="mt-2 text-xs leading-relaxed text-slate-400">{scene.description}</p>
            )}
            {scene.narration && (
              <div className="mt-3 rounded-lg border border-ink-700/60 bg-ink-900/50 px-3 py-2">
                <p className="text-[10px] uppercase tracking-wider text-slate-600">Narratsiya</p>
                <p className="mt-1 text-xs italic leading-relaxed text-slate-300">{scene.narration}</p>
              </div>
            )}
            {scene.dialogue && (
              <div className="mt-2 rounded-lg border border-ink-700/60 bg-ink-900/50 px-3 py-2">
                <p className="text-[10px] uppercase tracking-wider text-slate-600">Dialog</p>
                <p className="mt-1 text-xs leading-relaxed text-slate-300">{scene.dialogue}</p>
              </div>
            )}
          </article>
        ))}
      </div>
    </div>
  );
}
