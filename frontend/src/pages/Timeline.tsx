import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import type { Artifacts } from "../types";
import { useAsync } from "../hooks";
import EmptyState, { ErrorBox, Spinner } from "../components/EmptyState";
import Icon from "../components/Icon";
import PageHeader from "../components/PageHeader";
import { ProjectSelect, useProjectChoice } from "../components/ProjectSelect";

type Clip = { shot_index: number; duration_seconds: number; scene_id: string | null };

export default function Timeline() {
  const choice = useProjectChoice();
  const projectId = choice.selectedId;
  const [busy, setBusy] = useState(false);
  const [draft, setDraft] = useState<Clip[] | null>(null);
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);

  const artifacts = useAsync<Artifacts | null>(
    () => (projectId ? api.artifacts(projectId) : Promise.resolve(null)),
    [projectId],
  );

  const timeline = artifacts.data?.timeline ?? null;
  const shots = artifacts.data?.shots ?? [];
  const stored = (timeline?.clips ?? []) as Clip[];
  const clips = draft ?? stored;
  const total = clips.reduce((sum, clip) => sum + (clip.duration_seconds || 0), 0);
  const shotByIndex = new Map(shots.map((shot) => [shot.index, shot]));
  const dirty = draft !== null && JSON.stringify(draft) !== JSON.stringify(stored);

  useEffect(() => {
    setDraft(timeline ? (timeline.clips as Clip[]).map((clip) => ({ ...clip })) : null);
  }, [timeline]);

  const setDuration = (index: number, value: number) => {
    setDraft((current) =>
      current
        ? current.map((clip, position) =>
            position === index
              ? { ...clip, duration_seconds: Math.min(120, Math.max(0.2, value || 0.2)) }
              : clip,
          )
        : current,
    );
  };

  const move = (index: number, direction: -1 | 1) => {
    setDraft((current) => {
      if (!current) return current;
      const target = index + direction;
      if (target < 0 || target >= current.length) return current;
      const next = [...current];
      [next[index], next[target]] = [next[target], next[index]];
      return next;
    });
  };

  const save = async () => {
    if (!projectId || !draft) return;
    setSaving(true);
    setSaveError(null);
    try {
      await api.updateTimeline(projectId, {
        clips: draft.map((clip) => ({
          shot_index: clip.shot_index,
          duration_seconds: clip.duration_seconds,
          scene_id: clip.scene_id,
        })),
        aspect_ratio: timeline?.aspect_ratio,
        note: "Qo'lda tahrirlangan timeline rejasi.",
      });
      artifacts.reload();
    } catch (err) {
      setSaveError(err instanceof Error ? err.message : "Timeline'ni saqlab bo'lmadi");
    } finally {
      setSaving(false);
    }
  };

  const reset = () => {
    setDraft(stored.map((clip) => ({ ...clip })));
    setSaveError(null);
  };

  const replan = async () => {
    if (!projectId) return;
    if (!confirm("Kadr rejasi (SHOT_PLANNING) qayta hisoblansinmi? Timeline yangilanadi.")) return;
    setBusy(true);
    try {
      await api.retryStage(projectId, "SHOT_PLANNING");
      artifacts.reload();
    } catch (err) {
      alert(err instanceof Error ? err.message : "Qayta hisoblashda xatolik");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Ishlab chiqarish"
        title="Timeline muharriri"
        description="Kadrlar ketma-ketligi, davomiylik va tomonlar nisbati. Bu bosqichda timeline — tasdiqlangan reja; video fayllar generatsiya qilinmaguncha montaj qilinmaydi."
        actions={
          <>
            <ProjectSelect choice={choice} />
            {projectId && (
              <button className="btn" onClick={replan} disabled={busy}>
                <Icon name="refresh" size={14} />
                Qayta hisoblash
              </button>
            )}
          </>
        }
      />

      {choice.loading && <Spinner label="Loyihalar yuklanmoqda" />}
      {choice.error && <ErrorBox message={choice.error} retry={choice.reload} />}

      {!choice.loading && choice.projects.length === 0 && (
        <EmptyState
          icon="timeline"
          title="Timeline uchun loyiha yo'q"
          description="Avval loyiha yarating va ish oqimini kadr rejasigacha bajaring."
          action={
            <Link to="/new" className="btn btn-primary">
              Yangi loyiha
            </Link>
          }
        />
      )}

      {choice.selected && (
        <div className="space-y-4">
          {artifacts.loading && <Spinner label="Timeline yuklanmoqda" />}
          {artifacts.error && <ErrorBox message={artifacts.error} retry={artifacts.reload} />}

          {!artifacts.loading && !timeline && (
            <EmptyState
              icon="timeline"
              title="Timeline hali tayyor emas"
              description="Kadr rejasi (SHOT_PLANNING) bajarilgandan so'ng timeline avtomatik shakllanadi."
            />
          )}

          {timeline && (
            <>
              <div className="grid gap-3 sm:grid-cols-3">
                <Stat label="Kliplar" value={String(clips.length)} hint="Kadrlar soni" />
                <Stat label="Umumiy davomiylik" value={`${total.toFixed(1)}s`} hint="Barcha kadrlar yig'indisi" />
                <Stat label="Tomonlar nisbati" value={timeline.aspect_ratio ?? "16:9"} hint="Eksport formati" />
              </div>

              <div className="panel panel-pad">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <h2 className="text-sm font-semibold text-slate-100">Vaqt chizig'i</h2>
                    <span className="chip">
                      <Icon name="lock" size={12} />
                      Reja rejimi
                    </span>
                    {dirty && <span className="chip !border-amber/40 !text-amber">Saqlanmagan</span>}
                  </div>
                  <div className="flex items-center gap-2">
                    <button className="btn !px-3 !py-1.5 text-xs" type="button" onClick={reset} disabled={!dirty || saving}>
                      <Icon name="refresh" size={13} />
                      Qaytarish
                    </button>
                    <button
                      className="btn btn-primary !px-3 !py-1.5 text-xs"
                      type="button"
                      onClick={save}
                      disabled={!dirty || saving}
                    >
                      <Icon name="check" size={13} />
                      {saving ? "Saqlanmoqda..." : "Saqlash"}
                    </button>
                  </div>
                </div>

                <p className="mt-1 text-[11px] text-slate-500">
                  Kliplarni yuqoriga/pastga suring yoki davomiylikni o'zgartiring. Saqlanganda yangi timeline
                  versiyasi yaratiladi.
                </p>

                <div className="mt-3 space-y-2">
                  {clips.map((clip, index) => {
                    const width = total > 0 ? Math.max(6, (clip.duration_seconds / total) * 100) : 100;
                    const shot = shotByIndex.get(clip.shot_index);
                    return (
                      <div key={`${clip.shot_index}-${index}`} className="flex flex-wrap items-center gap-2">
                        <span className="mono w-10 shrink-0 text-[11px] text-slate-500">
                          #{String(clip.shot_index + 1).padStart(2, "0")}
                        </span>
                        <input
                          type="number"
                          min={0.2}
                          max={120}
                          step={0.1}
                          value={clip.duration_seconds}
                          onChange={(event) => setDuration(index, Number(event.target.value))}
                          className="input mono !w-20 !px-2 !py-1 text-[11px]"
                          aria-label={`Kadr ${clip.shot_index + 1} davomiyligi`}
                        />
                        <div className="min-w-[120px] flex-1">
                          <div
                            className="flex h-7 items-center overflow-hidden rounded-lg border border-accent/30 bg-gradient-to-r from-accent/25 to-accent/10 px-2"
                            style={{ width: `${width}%` }}
                          >
                            <span className="truncate text-[10px] text-slate-200">
                              {clip.duration_seconds.toFixed(1)}s
                            </span>
                          </div>
                        </div>
                        <span className="hidden w-48 shrink-0 truncate text-right text-[11px] text-slate-500 lg:block">
                          {shot?.description ?? (clip.scene_id ? "Sahna kadri" : "Kadr")}
                        </span>
                        <div className="flex shrink-0 gap-1">
                          <button
                            className="btn !px-1.5 !py-1 text-[10px]"
                            type="button"
                            onClick={() => move(index, -1)}
                            disabled={index === 0}
                            title="Yuqoriga"
                          >
                            ↑
                          </button>
                          <button
                            className="btn !px-1.5 !py-1 text-[10px]"
                            type="button"
                            onClick={() => move(index, 1)}
                            disabled={index === clips.length - 1}
                            title="Pastga"
                          >
                            ↓
                          </button>
                        </div>
                      </div>
                    );
                  })}
                </div>

                {saveError && (
                  <div className="mt-3">
                    <ErrorBox message={saveError} />
                  </div>
                )}

                {timeline.note && (
                  <p className="mt-4 rounded-lg border border-amber/25 bg-amber/[0.05] px-3 py-2 text-[11px] leading-relaxed text-amber">
                    {timeline.note}
                  </p>
                )}
              </div>

              <div className="panel panel-pad">
                <h2 className="text-sm font-semibold text-slate-100">Kadrlar ro'yxati</h2>
                <div className="mt-3 divide-y divide-ink-700/60">
                  {shots.map((shot) => (
                    <div key={shot.id} className="flex flex-wrap items-center gap-3 py-2.5">
                      <span className="mono w-10 text-[11px] text-slate-500">
                        {String(shot.index + 1).padStart(2, "0")}
                      </span>
                      <p className="min-w-0 flex-1 truncate text-xs text-slate-300">{shot.description}</p>
                      <span className="chip !py-0.5 text-[10px]">
                        {String(shot.camera.shot_type ?? "shot")} · {String(shot.camera.movement ?? "statik")}
                      </span>
                      <span className="mono text-[11px] text-slate-500">{shot.duration_seconds.toFixed(1)}s</span>
                    </div>
                  ))}
                  {shots.length === 0 && (
                    <p className="py-4 text-xs text-slate-500">Kadrlar hali rejalashtirilmagan.</p>
                  )}
                </div>
              </div>
            </>
          )}
        </div>
      )}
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
