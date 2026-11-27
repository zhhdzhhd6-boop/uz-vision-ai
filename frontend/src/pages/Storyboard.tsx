import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api";
import type { Artifacts, StageOutput, Workflow } from "../types";
import { useAsync } from "../hooks";
import EmptyState, { ErrorBox, Spinner } from "../components/EmptyState";
import Icon from "../components/Icon";
import PageHeader from "../components/PageHeader";
import { ModeBadge, StatusBadge } from "../components/Status";

export default function StoryboardPage() {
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
    () => (id ? api.stage(id, "STORYBOARD_GENERATION").catch(() => null) : Promise.resolve(null)),
    [id],
  );

  const step = workflow.data?.steps.find((item) => item.stage === "STORYBOARD_GENERATION");
  const shots = artifacts.data?.shots ?? [];
  const scenes = artifacts.data?.scenes ?? [];
  const status = stage.data?.status ?? step?.status ?? "pending";

  const retry = async () => {
    if (!id) return;
    if (!confirm("Storyboard va undan keyingi bosqichlar qayta ishga tushirilsinmi?")) return;
    setBusy(true);
    try {
      await api.retryStage(id, "STORYBOARD_GENERATION");
      workflow.reload();
      artifacts.reload();
      stage.reload();
    } catch (err) {
      alert(err instanceof Error ? err.message : "Qayta ishga tushirishda xatolik");
    } finally {
      setBusy(false);
    }
  };

  if (workflow.loading) return <Spinner label="Storyboard yuklanmoqda" />;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Kreativ"
        title={workflow.data?.project.title ?? "Storyboard"}
        description="Har bir sahna uchun kadrlar, rakurs va kamera harakati. Bu reja bo'lib, tasvir yaratilmagan bo'lsa real rasm sifatida ko'rsatilmaydi."
        actions={
          <>
            <Link to={id ? `/projects/${id}` : "/"} className="btn">
              <Icon name="arrowLeft" size={14} />
              Ish maydoni
            </Link>
            <button className="btn btn-primary" onClick={retry} disabled={busy || !id}>
              <Icon name="refresh" size={14} />
              Qayta rejalash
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
        <span className="chip !py-0.5 text-[10px]">{scenes.length} sahna</span>
        <span className="chip !py-0.5 text-[10px]">{shots.length} kadr</span>
      </div>

      {stage.data?.error && <ErrorBox message={stage.data.error} />}

      {artifacts.loading && <Spinner label="Kadrlar yuklanmoqda" />}

      {!artifacts.loading && shots.length === 0 && (
        <EmptyState
          icon="image"
          title="Storyboard hali tayyor emas"
          description="Ssenariy va storyboard bosqichlari tugagach kadrlar rejasi shu yerda paydo bo'ladi."
          action={
            id ? (
              <Link to={`/projects/${id}`} className="btn btn-primary">
                Ish maydoniga o'tish
              </Link>
            ) : undefined
          }
        />
      )}

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {shots.map((shot) => {
          const scene = scenes.find((item) => item.id === shot.scene_id);
          return (
            <article key={shot.id} className="panel overflow-hidden">
              <div className="flex aspect-video items-center justify-center border-b border-ink-700/60 bg-gradient-to-br from-ink-800 to-ink-900">
                <div className="text-center">
                  <Icon name="image" size={26} className="mx-auto text-slate-600" />
                  <p className="mt-2 text-[10px] uppercase tracking-wider text-slate-600">Kadr rejasi</p>
                </div>
              </div>
              <div className="p-4">
                <div className="flex items-center justify-between gap-2">
                  <span className="mono text-[11px] text-slate-500">
                    #{String(shot.index + 1).padStart(2, "0")}
                  </span>
                  <span className="mono text-[11px] text-slate-500">{shot.duration_seconds.toFixed(1)}s</span>
                </div>
                <p className="mt-2 line-clamp-3 text-xs leading-relaxed text-slate-300">{shot.description}</p>
                <div className="mt-3 flex flex-wrap gap-1.5">
                  <span className="chip !py-0.5 text-[10px]">{String(shot.camera.shot_type ?? "shot")}</span>
                  <span className="chip !py-0.5 text-[10px]">{String(shot.camera.movement ?? "statik")}</span>
                  {shot.camera.framing && (
                    <span className="chip !py-0.5 text-[10px]">{String(shot.camera.framing)}</span>
                  )}
                </div>
                {scene && <p className="mt-2 truncate text-[10px] text-slate-600">{scene.title}</p>}
              </div>
            </article>
          );
        })}
      </div>
    </div>
  );
}
