import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api";
import type { Artifacts, StageOutput, Workflow } from "../types";
import { useAsync } from "../hooks";
import EmptyState, { ErrorBox, Spinner } from "../components/EmptyState";
import Icon from "../components/Icon";
import PageHeader from "../components/PageHeader";
import { ModeBadge, StatusBadge } from "../components/Status";

export default function CharactersPage() {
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
    () => (id ? api.stage(id, "CHARACTER_DESIGN").catch(() => null) : Promise.resolve(null)),
    [id],
  );

  const step = workflow.data?.steps.find((item) => item.stage === "CHARACTER_DESIGN");
  const characters = artifacts.data?.characters ?? [];
  const status = stage.data?.status ?? step?.status ?? "pending";

  const retry = async () => {
    if (!id) return;
    if (!confirm("Personajlar va undan keyingi bosqichlar qayta ishga tushirilsinmi?")) return;
    setBusy(true);
    try {
      await api.retryStage(id, "CHARACTER_DESIGN");
      workflow.reload();
      artifacts.reload();
      stage.reload();
    } catch (err) {
      alert(err instanceof Error ? err.message : "Qayta ishga tushirishda xatolik");
    } finally {
      setBusy(false);
    }
  };

  if (workflow.loading) return <Spinner label="Personajlar yuklanmoqda" />;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Kreativ"
        title={workflow.data?.project.title ?? "Personajlar"}
        description="Tashqi ko'rinish va davomiylik qoidalari. Personajlar tavsifi rejim belgisi bilan ko'rsatiladi; offline shablon real AI mahsuli emas."
        actions={
          <>
            <Link to={id ? `/projects/${id}` : "/"} className="btn">
              <Icon name="arrowLeft" size={14} />
              Ish maydoni
            </Link>
            <button className="btn btn-primary" onClick={retry} disabled={busy || !id}>
              <Icon name="refresh" size={14} />
              Qayta dizayn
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
        <span className="chip !py-0.5 text-[10px]">{characters.length} personaj</span>
      </div>

      {stage.data?.error && <ErrorBox message={stage.data.error} />}

      {artifacts.loading && <Spinner label="Personajlar yuklanmoqda" />}

      {!artifacts.loading && characters.length === 0 && (
        <EmptyState
          icon="spark"
          title="Personajlar hali tayyor emas"
          description="Personaj dizayni bosqichi tugagach tavsiflar shu yerda paydo bo'ladi."
          action={
            id ? (
              <Link to={`/projects/${id}`} className="btn btn-primary">
                Ish maydoniga o'tish
              </Link>
            ) : undefined
          }
        />
      )}

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {characters.map((character) => (
          <article key={character.id} className="panel panel-pad">
            <div className="flex items-center gap-3">
              <span className="flex h-11 w-11 items-center justify-center rounded-full bg-gradient-to-br from-accent/30 to-indigo-500/20 text-sm font-semibold text-white">
                {character.name.slice(0, 1).toUpperCase()}
              </span>
              <div className="min-w-0">
                <p className="truncate text-sm font-semibold text-slate-100">{character.name}</p>
                <p className="text-[10px] uppercase tracking-wider text-slate-600">Personaj</p>
              </div>
            </div>
            {character.description && (
              <p className="mt-3 text-xs leading-relaxed text-slate-400">{character.description}</p>
            )}
            {character.appearance && (
              <div className="mt-3">
                <p className="text-[10px] uppercase tracking-wider text-slate-600">Tashqi ko'rinish</p>
                <p className="mt-1 text-xs leading-relaxed text-slate-300">{character.appearance}</p>
              </div>
            )}
            {character.continuity_notes && (
              <div className="mt-2 rounded-lg border border-ink-700/60 bg-ink-900/50 px-3 py-2">
                <p className="text-[10px] uppercase tracking-wider text-slate-600">Davomiylik</p>
                <p className="mt-1 text-xs leading-relaxed text-slate-300">{character.continuity_notes}</p>
              </div>
            )}
          </article>
        ))}
      </div>
    </div>
  );
}
