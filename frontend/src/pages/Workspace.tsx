import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, formatBytes, formatDate, streamEvents } from "../api";
import type { Artifacts, StageOutput, Step, Workflow } from "../types";
import { useAsync } from "../hooks";
import { ErrorBox, Spinner } from "../components/EmptyState";
import EmptyState from "../components/EmptyState";
import Icon from "../components/Icon";
import MediaPreview from "../components/MediaPreview";
import { ModeBadge, ProgressBar, StatusBadge, statusLabel } from "../components/Status";

const STAGE_LABELS: Record<string, string> = {
  BRIEF_ANALYSIS: "Kreativ brif",
  SCRIPT_GENERATION: "Ssenariy",
  STORYBOARD_GENERATION: "Storyboard",
  CHARACTER_DESIGN: "Personajlar",
  SHOT_PLANNING: "Kadr rejasi",
  IMAGE_GENERATION: "Rasm generatsiyasi",
  VIDEO_GENERATION: "Video generatsiyasi",
  AUDIO_GENERATION: "Audio",
  VIDEO_EDITING: "Montaj",
  QUALITY_CONTROL: "Sifat nazorati",
  FINAL_EXPORT: "Yakuniy eksport",
};

const STAGE_HINTS: Record<string, string> = {
  BRIEF_ANALYSIS: "G'oyani tahlil qilib, logline, janr va vizual uslubni belgilaydi.",
  SCRIPT_GENERATION: "Sahnalar, narratsiya va dialoglardan iborat ssenariy.",
  STORYBOARD_GENERATION: "Har bir sahna uchun kadrlar va rakurslar rejasi.",
  CHARACTER_DESIGN: "Personaj tashqi ko'rinishi va davomiylik qoidalari.",
  SHOT_PLANNING: "Kamera harakati, plan va davomiylikni hisoblaydi.",
  IMAGE_GENERATION: "Bepul rasm API orqali kadr tasvirlarini yaratadi.",
  VIDEO_GENERATION: "Tayyor rasmlardan deterministik Ken Burns video yig'adi (AI video emas).",
  AUDIO_GENERATION: "Narratsiya bepul edge-tts orqali sintezlanadi.",
  VIDEO_EDITING: "Video va audioni ffmpeg bilan yakuniy montaj qiladi.",
  QUALITY_CONTROL: "Natijalarni tekshirish va qayta generatsiya.",
  FINAL_EXPORT: "Yakuniy videoni eksport qilish.",
};

type Tab = "stages" | "brief" | "script" | "storyboard" | "characters" | "shots";

interface StreamPayload {
  project_status?: string;
  job_status?: string | null;
  current_stage?: string | null;
  message?: string | null;
  error?: string | null;
  steps?: Step[];
}

export default function Workspace() {
  const { id = "" } = useParams();
  const navigate = useNavigate();
  const [workflow, setWorkflow] = useState<Workflow | null>(null);
  const [artifacts, setArtifacts] = useState<Artifacts | null>(null);
  const [brief, setBrief] = useState<StageOutput | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [tab, setTab] = useState<Tab>("stages");
  const [busy, setBusy] = useState<string | null>(null);
  const [renaming, setRenaming] = useState(false);
  const [titleDraft, setTitleDraft] = useState("");
  const [exporting, setExporting] = useState(false);
  const [live, setLive] = useState<"connecting" | "live" | "polling">("connecting");
  const completedRef = useRef(-1);

  const load = useCallback(async () => {
    setError(null);
    try {
      const [work, art, briefStage] = await Promise.all([
        api.getWorkflow(id),
        api.artifacts(id),
        api.stage(id, "BRIEF_ANALYSIS").catch(() => null),
      ]);
      setWorkflow(work);
      setArtifacts(art);
      setBrief(briefStage);
      completedRef.current = work.steps.filter((step) => step.status === "completed").length;
    } catch (err) {
      setError(err instanceof Error ? err.message : "Loyiha yuklanmadi");
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    setLoading(true);
    load();
  }, [load]);

  useEffect(() => {
    if (!id) return;
    let disposed = false;
    const stop = streamEvents(
      id,
      (payload) => {
        if (disposed) return;
        const event = payload as StreamPayload;
        setLive("live");
        setWorkflow((current) => {
          if (!current) return current;
          const steps = event.steps ?? current.steps;
          const completed = steps.filter((step) => step.status === "completed").length;
          const shouldRefresh = completed !== completedRef.current;
          if (shouldRefresh) {
            completedRef.current = completed;
            void api.artifacts(id).then(setArtifacts).catch(() => undefined);
            void api.stage(id, "BRIEF_ANALYSIS").then(setBrief).catch(() => undefined);
          }
          return {
            ...current,
            project: { ...current.project, status: event.project_status ?? current.project.status },
            job: current.job
              ? {
                  ...current.job,
                  status: event.job_status ?? current.job.status,
                  current_stage: (event.current_stage as string | null) ?? current.job.current_stage,
                  message: (event.message as string | null) ?? current.job.message,
                  error: (event.error as string | null) ?? current.job.error,
                }
              : current.job,
            steps,
          };
        });
      },
      () => {
        if (!disposed) setLive("polling");
      },
    );
    return () => {
      disposed = true;
      stop();
    };
  }, [id]);

  useEffect(() => {
    if (live !== "polling") return;
    const timer = setInterval(() => {
      api.getWorkflow(id).then(setWorkflow).catch(() => undefined);
    }, 4000);
    return () => clearInterval(timer);
  }, [live, id]);

  const providers = useAsync(() => api.providers(), []);

  if (loading) return <Spinner label="Loyiha yuklanmoqda" />;
  if (error || !workflow)
    return (
      <div className="space-y-4">
        <ErrorBox message={error ?? "Loyiha topilmadi"} retry={load} />
        <Link to="/" className="btn">
          <Icon name="arrowLeft" size={14} />
          Boshqaruv paneliga qaytish
        </Link>
      </div>
    );

  const { project, job, steps } = workflow;
  const completed = steps.filter((step) => step.status === "completed").length;
  const offlineSteps = steps.filter((step) => step.mode?.startsWith("offline"));
  const jobStatus = job?.status ?? project.status;
  const finalVideo =
    (artifacts?.assets ?? []).find((asset) => asset.kind === "video" && asset.name === "final.mp4") ??
    (artifacts?.assets ?? []).find((asset) => asset.kind === "video");
  const providerConfigured = (providers.data ?? []).some((provider) => provider.configured);

  const runAction = async (label: string, action: () => Promise<unknown>) => {
    setBusy(label);
    try {
      await action();
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Amal bajarilmadi");
    } finally {
      setBusy(null);
    }
  };

  const start = (restart = false) => {
    if (restart && !confirm("Barcha bosqichlar qaytadan boshlanadi. Davom etilsinmi?")) return;
    void runAction("start", () => api.start(id, restart));
  };
  const pause = () => void runAction("pause", () => api.pause(id));
  const resume = () => void runAction("resume", () => api.resume(id));
  const cancel = () => {
    if (!confirm("Ish oqimi bekor qilinsinmi? Progress saqlanadi.")) return;
    void runAction("cancel", () => api.cancel(id));
  };
  const retry = (stage: string) => {
    if (!confirm(`${STAGE_LABELS[stage] ?? stage} va keyingi bosqichlar qayta ishga tushiriladi. Davom etilsinmi?`))
      return;
    void runAction(`retry-${stage}`, () => api.retryStage(id, stage));
  };
  const remove = async () => {
    if (!confirm("Loyiha butunlay o'chirilsinmi? Bu amalni qaytarib bo'lmaydi.")) return;
    setBusy("delete");
    try {
      await api.deleteProject(id);
      navigate("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "O'chirishda xatolik");
    } finally {
      setBusy(null);
    }
  };

  const saveTitle = async () => {
    const next = titleDraft.trim();
    if (!next) return;
    if (next === project.title) {
      setRenaming(false);
      return;
    }
    setBusy("rename");
    try {
      await api.updateProject(id, { title: next });
      setRenaming(false);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Nomni o'zgartirib bo'lmadi");
    } finally {
      setBusy(null);
    }
  };

  const exportManifest = async () => {
    setExporting(true);
    try {
      await api.exportManifest(id, project.title);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Eksport qilib bo'lmadi");
    } finally {
      setExporting(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center gap-3">
        <Link to="/" className="btn btn-ghost !p-2" aria-label="Orqaga">
          <Icon name="arrowLeft" size={17} />
        </Link>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            {renaming ? (
              <>
                <input
                  className="input !w-auto min-w-[220px] !py-1 text-base"
                  value={titleDraft}
                  onChange={(event) => setTitleDraft(event.target.value)}
                  onKeyDown={(event) => {
                    if (event.key === "Enter") void saveTitle();
                    if (event.key === "Escape") setRenaming(false);
                  }}
                  maxLength={200}
                  autoFocus
                />
                <button className="btn !px-2 !py-1" onClick={saveTitle} disabled={busy !== null} title="Saqlash">
                  <Icon name="check" size={14} />
                </button>
                <button className="btn btn-ghost !px-2 !py-1" onClick={() => setRenaming(false)} title="Bekor qilish">
                  <Icon name="x" size={14} />
                </button>
              </>
            ) : (
              <>
                <h1 className="truncate text-xl font-semibold tracking-tight text-white">{project.title}</h1>
                <button
                  className="btn btn-ghost !px-2 !py-1"
                  onClick={() => {
                    setTitleDraft(project.title);
                    setRenaming(true);
                  }}
                  title="Nomini o'zgartirish"
                >
                  <Icon name="settings" size={13} />
                </button>
              </>
            )}
            <StatusBadge status={project.status} />
            <span
              className={`chip ${
                live === "live" ? "!border-mint/30 !text-mint" : live === "polling" ? "!border-amber/30 !text-amber" : ""
              }`}
              title="Jonli progress kanali"
            >
              <span className={`h-1.5 w-1.5 rounded-full ${live === "live" ? "bg-mint pulse-dot" : "bg-amber"}`} />
              {live === "live" ? "LIVE" : live === "polling" ? "POLLING" : "ULANMOQDA"}
            </span>
          </div>
          <p className="mt-1 text-xs text-slate-500">
            {project.language.toUpperCase()} · {project.content_type} · {project.aspect_ratio} ·{" "}
            {project.target_duration_seconds}s · yangilandi {formatDate(project.updated_at)}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {["running", "queued"].includes(jobStatus) && (
            <button className="btn" onClick={pause} disabled={busy !== null}>
              <Icon name="pause" size={14} />
              To'xtatish
            </button>
          )}
          {["paused", "waiting_for_free_quota", "failed"].includes(jobStatus) && (
            <button className="btn btn-primary" onClick={resume} disabled={busy !== null}>
              <Icon name="play" size={14} />
              Davom ettirish
            </button>
          )}
          {["draft", "idle", "cancelled"].includes(jobStatus) && (
            <button className="btn btn-primary" onClick={() => start(false)} disabled={busy !== null}>
              <Icon name="play" size={14} />
              Boshlash
            </button>
          )}
          {["running", "queued", "paused", "waiting_for_free_quota"].includes(jobStatus) && (
            <button className="btn btn-danger" onClick={cancel} disabled={busy !== null}>
              <Icon name="stop" size={14} />
              Bekor qilish
            </button>
          )}
          <button className="btn" onClick={exportManifest} disabled={exporting} title="Loyiha manifestini JSON sifatida yuklab olish">
            <Icon name="render" size={14} />
            {exporting ? "Eksport..." : "Manifest"}
          </button>
          <button className="btn" onClick={() => start(true)} disabled={busy !== null} title="Barcha bosqichlarni qaytadan boshlash">
            <Icon name="refresh" size={14} />
            Qayta boshlash
          </button>
        </div>
      </div>

      <div className="panel panel-pad">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <span className="mono text-sm text-slate-300">
              {completed}/{steps.length}
            </span>
            <span className="text-xs text-slate-500">bosqich yakunlangan</span>
            {job?.current_stage && (
              <span className="chip">
                <span className="h-1.5 w-1.5 rounded-full bg-accent pulse-dot" />
                {STAGE_LABELS[job.current_stage] ?? job.current_stage}
              </span>
            )}
          </div>
          <div className="flex items-center gap-2 text-[11px] text-slate-500">
            <Icon name="cloud" size={13} />
            Bulutli ish oqimi · lokal GPU talab qilinmaydi
          </div>
        </div>
        <div className="mt-3">
          <ProgressBar value={completed} total={steps.length} />
        </div>
        {(job?.message || job?.error) && (
          <div
            className={`mt-4 flex items-start gap-2 rounded-lg border px-3 py-2.5 text-xs leading-relaxed ${
              job?.status === "failed"
                ? "border-coral/30 bg-coral/[0.07] text-coral"
                : job?.status === "waiting_for_free_quota"
                  ? "border-amber/30 bg-amber/[0.07] text-amber"
                  : "border-ink-600 bg-ink-900 text-slate-300"
            }`}
          >
            <Icon name={job?.status === "failed" ? "alert" : "spark"} size={14} className="mt-0.5 shrink-0" />
            <span>{job?.error || job?.message}</span>
          </div>
        )}
        {offlineSteps.length > 0 && (
          <div className="mt-3 flex flex-wrap items-center gap-2 rounded-lg border border-amber/25 bg-amber/[0.05] px-3 py-2 text-[11px] text-amber">
            <Icon name="alert" size={13} />
            <span>
              {offlineSteps.length} ta bosqich offline shablon bilan yakunlandi. Bu real AI natijasi emas.
            </span>
            {!providerConfigured && (
              <Link to="/providers" className="underline decoration-amber/40 hover:text-white">
                Bepul provayder sozlash
              </Link>
            )}
          </div>
        )}
      </div>

      <div className="flex flex-wrap gap-1 rounded-xl border border-ink-700 bg-ink-900/60 p-1">
        {(
          [
            ["stages", "Ish oqimi", steps.length],
            ["brief", "Brif", brief?.output ? 1 : 0],
            ["script", "Ssenariy", artifacts?.scenes.length ?? 0],
            ["storyboard", "Storyboard", artifacts?.shots.length ?? 0],
            ["characters", "Personajlar", artifacts?.characters.length ?? 0],
            ["shots", "Kadrlar", artifacts?.shots.length ?? 0],
          ] as [Tab, string, number][]
        ).map(([key, label, count]) => (
          <button
            key={key}
            onClick={() => setTab(key)}
            className={`flex items-center gap-2 rounded-lg px-3 py-2 text-xs font-medium transition ${
              tab === key ? "bg-ink-700 text-white" : "text-slate-400 hover:text-slate-200"
            }`}
          >
            {label}
            <span className="mono rounded bg-ink-950/60 px-1.5 py-0.5 text-[10px] text-slate-500">{count}</span>
          </button>
        ))}
      </div>

      {finalVideo && (
        <section className="panel overflow-hidden">
          <div className="flex flex-wrap items-center justify-between gap-3 px-5 py-3">
            <div>
              <h2 className="text-sm font-semibold text-slate-100">Yakuniy video</h2>
              <p className="text-[11px] text-slate-500">
                Deterministik montaj · AI video generatsiyasi emas · {formatBytes(finalVideo.size_bytes)}
              </p>
            </div>
            <div className="flex items-center gap-2">
              <ModeBadge mode={finalVideo.mode} />
              <a href={finalVideo.uri} download className="btn btn-primary !px-3 !py-1.5 text-xs">
                <Icon name="render" size={13} />
                Yuklab olish
              </a>
            </div>
          </div>
          <MediaPreview asset={finalVideo} maxHeight="34rem" />
        </section>
      )}

      <div className="grid gap-5 xl:grid-cols-[1.7fr_1fr]">
        <div className="space-y-5">
          {tab === "stages" && (
            <section className="panel divide-y divide-ink-700/60">
              {steps.map((step, index) => (
                <div key={step.stage} className="flex flex-wrap items-start gap-3 px-4 py-4 sm:px-5">
                  <span
                    className={`mono mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border text-[11px] ${
                      step.status === "completed"
                        ? "border-mint/40 bg-mint/10 text-mint"
                        : step.status === "running"
                          ? "border-accent/50 bg-accent/10 text-accent-soft"
                          : step.status === "blocked"
                            ? "border-amber/40 bg-amber/10 text-amber"
                            : step.status === "failed"
                              ? "border-coral/40 bg-coral/10 text-coral"
                              : "border-ink-600 bg-ink-800 text-slate-500"
                    }`}
                  >
                    {step.status === "completed" ? <Icon name="check" size={13} /> : index + 1}
                  </span>
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <p className="text-sm font-medium text-slate-100">{STAGE_LABELS[step.stage] ?? step.stage}</p>
                      <ModeBadge mode={step.mode} />
                      <span
                        className={`text-[10px] uppercase tracking-wide ${
                          step.status === "completed"
                            ? "text-mint"
                            : step.status === "running"
                              ? "text-accent-soft"
                              : step.status === "blocked"
                                ? "text-amber"
                                : step.status === "failed"
                                  ? "text-coral"
                                  : "text-slate-600"
                        }`}
                      >
                        {statusLabel(step.status)}
                      </span>
                      {step.attempts > 0 && (
                        <span className="mono text-[10px] text-slate-600">urinish {step.attempts}</span>
                      )}
                    </div>
                    <p className="mt-1 text-xs leading-relaxed text-slate-500">{STAGE_HINTS[step.stage]}</p>
                    {step.provider && (
                      <p className="mono mt-1.5 text-[10px] text-slate-600">
                        {step.provider} / {step.model}
                      </p>
                    )}
                    {step.error && (
                      <p
                        className={`mt-2 rounded border px-2.5 py-1.5 text-[11px] leading-relaxed ${
                          step.status === "failed"
                            ? "border-coral/25 bg-coral/[0.06] text-coral"
                            : "border-amber/25 bg-amber/[0.06] text-amber"
                        }`}
                      >
                        {step.error}
                      </p>
                    )}
                  </div>
                  <div className="flex shrink-0 items-center gap-2">
                    {step.status === "running" && (
                      <span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-ink-600 border-t-accent" />
                    )}
                    {["blocked", "failed"].includes(step.status) && (
                      <button
                        className="btn !px-2.5 !py-1.5 text-[11px]"
                        onClick={() => retry(step.stage)}
                        disabled={busy !== null}
                      >
                        <Icon name="refresh" size={12} />
                        Qayta
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </section>
          )}

          {tab === "brief" && (
            <section className="panel panel-pad">
              {!brief?.output ? (
                <EmptyState
                  icon="spark"
                  title="Brif hali tayyor emas"
                  description="Birinchi bosqich yakunlangach kreativ brif shu yerda ko'rinadi."
                />
              ) : (
                <div className="space-y-4">
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="text-lg font-semibold text-white">
                      {String(brief.output.title ?? project.title)}
                    </h2>
                    <ModeBadge mode={brief.mode} />
                  </div>
                  <p className="text-sm leading-relaxed text-slate-300">{String(brief.output.logline ?? "")}</p>
                  <div className="grid gap-3 sm:grid-cols-2">
                    <Info label="Sinopsis" value={String(brief.output.synopsis ?? "—")} wide />
                    <Info label="Ohang" value={String(brief.output.tone ?? "—")} />
                    <Info label="Vizual uslub" value={String(brief.output.visual_style ?? "—")} />
                    <Info label="Auditoriya" value={String(brief.output.audience ?? "—")} />
                    <Info label="Til" value={String(brief.output.language ?? project.language)} />
                  </div>
                  {typeof brief.output.note === "string" && (
                    <p className="rounded-lg border border-amber/25 bg-amber/[0.06] px-3 py-2 text-[11px] text-amber">
                      {brief.output.note}
                    </p>
                  )}
                </div>
              )}
            </section>
          )}

          {tab === "script" && (
            <section className="panel panel-pad">
              <SectionHeader
                title="Ssenariy"
                subtitle={`${artifacts?.scenes.length ?? 0} sahna`}
                link={`/projects/${id}/script`}
              />
              {!artifacts?.scenes.length ? (
                <EmptyState icon="history" title="Ssenariy hali yo'q" description="Ssenariy bosqichi yakunlangach sahnalar paydo bo'ladi." />
              ) : (
                <div className="space-y-3">
                  {artifacts.script?.note && (
                    <p className="rounded-lg border border-amber/25 bg-amber/[0.06] px-3 py-2 text-[11px] text-amber">
                      {artifacts.script.note}
                    </p>
                  )}
                  {artifacts.scenes.map((scene) => (
                    <article key={scene.id} className="rounded-xl border border-ink-700/60 bg-ink-900/50 p-4">
                      <div className="flex items-center justify-between gap-3">
                        <h3 className="text-sm font-medium text-slate-100">{scene.title}</h3>
                        <span className="mono chip">{scene.duration_seconds}s</span>
                      </div>
                      <p className="mt-2 text-xs leading-relaxed text-slate-400">{scene.description}</p>
                      {scene.narration && (
                        <p className="mt-2 border-l-2 border-accent/40 pl-3 text-xs italic leading-relaxed text-slate-300">
                          {scene.narration}
                        </p>
                      )}
                      {scene.dialogue && (
                        <p className="mt-2 text-xs leading-relaxed text-slate-400">Dialog: {scene.dialogue}</p>
                      )}
                    </article>
                  ))}
                </div>
              )}
            </section>
          )}

          {tab === "storyboard" && (
            <section className="panel panel-pad">
              <SectionHeader
                title="Storyboard"
                subtitle={`${artifacts?.shots.length ?? 0} kadr`}
                link={`/projects/${id}/storyboard`}
              />
              {!artifacts?.shots.length ? (
                <EmptyState icon="image" title="Storyboard hali yo'q" description="Kadrlar rejasi tayyorlangach bu yerda ko'rinadi." />
              ) : (
                <div className="grid gap-3 sm:grid-cols-2">
                  {artifacts.shots.map((shot) => (
                    <article key={shot.id} className="rounded-xl border border-ink-700/60 bg-ink-900/50 p-3">
                      <div className="flex items-center justify-between">
                        <span className="mono text-[11px] text-slate-500">KADR {shot.index + 1}</span>
                        <span className="chip">{shot.camera?.shot_type ?? "plan"}</span>
                      </div>
                      <p className="mt-2 line-clamp-3 text-xs leading-relaxed text-slate-400">{shot.description}</p>
                      <div className="mt-3 flex items-center justify-between text-[10px] text-slate-600">
                        <span>{shot.camera?.movement ?? "statik"}</span>
                        <span className="mono">{shot.duration_seconds}s</span>
                      </div>
                    </article>
                  ))}
                </div>
              )}
            </section>
          )}

          {tab === "characters" && (
            <section className="panel panel-pad">
              <SectionHeader
                title="Personajlar"
                subtitle={`${artifacts?.characters.length ?? 0} personaj`}
                link={`/projects/${id}/characters`}
              />
              {!artifacts?.characters.length ? (
                <EmptyState icon="spark" title="Personajlar hali yo'q" description="Personaj dizayni bosqichi yakunlangach kartalar paydo bo'ladi." />
              ) : (
                <div className="grid gap-3 sm:grid-cols-2">
                  {artifacts.characters.map((character) => (
                    <article key={character.id} className="rounded-xl border border-ink-700/60 bg-ink-900/50 p-4">
                      <h3 className="text-sm font-medium text-slate-100">{character.name}</h3>
                      <p className="mt-2 text-xs leading-relaxed text-slate-400">{character.description}</p>
                      <dl className="mt-3 space-y-1.5 text-[11px]">
                        <div>
                          <dt className="text-slate-600">Ko'rinish</dt>
                          <dd className="text-slate-400">{character.appearance || "—"}</dd>
                        </div>
                        <div>
                          <dt className="text-slate-600">Davomiylik</dt>
                          <dd className="text-slate-400">{character.continuity_notes || "—"}</dd>
                        </div>
                      </dl>
                    </article>
                  ))}
                </div>
              )}
            </section>
          )}

          {tab === "shots" && (
            <section className="panel panel-pad">
              <SectionHeader title="Kadr rejasi" subtitle="Kamera va davomiylik" />
              {!artifacts?.shots.length ? (
                <EmptyState icon="video" title="Kadr rejasi hali yo'q" />
              ) : (
                <div className="space-y-2">
                  {artifacts.shots.map((shot) => (
                    <div
                      key={shot.id}
                      className="flex flex-wrap items-center gap-3 rounded-lg border border-ink-700/60 px-3 py-2.5"
                    >
                      <span className="mono text-[11px] text-slate-500">{String(shot.index + 1).padStart(2, "0")}</span>
                      <span className="min-w-0 flex-1 truncate text-xs text-slate-300">{shot.description}</span>
                      <span className="chip">{shot.camera?.shot_type ?? "—"}</span>
                      <span className="chip">{shot.camera?.movement ?? "—"}</span>
                      <span className="mono text-[11px] text-slate-500">{shot.duration_seconds}s</span>
                      <span className="text-[10px] uppercase text-slate-600">{shot.status}</span>
                    </div>
                  ))}
                </div>
              )}
            </section>
          )}
        </div>

        <aside className="space-y-5">
          <div className="panel panel-pad">
            <h2 className="text-sm font-semibold text-slate-100">Loyiha ma'lumotlari</h2>
            <dl className="mt-3 space-y-2.5 text-xs">
              <Row label="Holat" value={<StatusBadge status={project.status} />} />
              <Row label="Format" value={project.content_type} />
              <Row label="Til" value={project.language.toUpperCase()} />
              <Row label="Nisbat" value={project.aspect_ratio} />
              <Row label="Davomiylik" value={`${project.target_duration_seconds}s`} />
              <Row label="Yaratilgan" value={formatDate(project.created_at)} />
            </dl>
            <div className="mt-4 space-y-2">
              <Link to={`/projects/${id}/script`} className="btn w-full !justify-between">
                Ssenariyni ochish
                <Icon name="chevron" size={14} />
              </Link>
              <Link to={`/projects/${id}/storyboard`} className="btn w-full !justify-between">
                Storyboard
                <Icon name="chevron" size={14} />
              </Link>
              <Link to="/timeline" className="btn w-full !justify-between">
                Timeline
                <Icon name="chevron" size={14} />
              </Link>
            </div>
          </div>

          <div className="panel panel-pad">
            <h2 className="text-sm font-semibold text-slate-100">Bildirishnomalar</h2>
            <div className="mt-3 space-y-2">
              {workflow.notifications.length === 0 && (
                <p className="text-xs text-slate-500">Hozircha bildirishnoma yo'q.</p>
              )}
              {workflow.notifications.map((note, index) => (
                <p key={index} className="rounded-lg border border-ink-700/60 bg-ink-900/50 px-3 py-2 text-[11px] leading-relaxed text-slate-400">
                  {note}
                </p>
              ))}
            </div>
          </div>

          <div className="panel panel-pad">
            <h2 className="text-sm font-semibold text-slate-100">Xavfli zona</h2>
            <p className="mt-1 text-[11px] leading-relaxed text-slate-500">
              Loyihani o'chirish barcha sahnalar, kadrlar va aktivlarni o'chiradi.
            </p>
            <button className="btn btn-danger mt-3 w-full" onClick={remove} disabled={busy !== null}>
              <Icon name="x" size={14} />
              Loyihani o'chirish
            </button>
          </div>
        </aside>
      </div>
    </div>
  );
}

function SectionHeader({ title, subtitle, link }: { title: string; subtitle: string; link?: string }) {
  return (
    <div className="mb-4 flex items-center justify-between">
      <div>
        <h2 className="text-sm font-semibold text-slate-100">{title}</h2>
        <p className="text-[11px] text-slate-500">{subtitle}</p>
      </div>
      {link && (
        <Link to={link} className="btn btn-ghost !px-2 !py-1 text-[11px]">
          To'liq ochish
          <Icon name="chevron" size={12} />
        </Link>
      )}
    </div>
  );
}

function Info({ label, value, wide = false }: { label: string; value: string; wide?: boolean }) {
  return (
    <div className={`rounded-lg border border-ink-700/60 bg-ink-900/40 px-3 py-2.5 ${wide ? "sm:col-span-2" : ""}`}>
      <p className="text-[10px] uppercase tracking-wider text-slate-600">{label}</p>
      <p className="mt-1 text-xs leading-relaxed text-slate-300">{value}</p>
    </div>
  );
}

function Row({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-3">
      <dt className="text-slate-500">{label}</dt>
      <dd className="text-right text-slate-300">{value}</dd>
    </div>
  );
}
