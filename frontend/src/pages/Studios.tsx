import { useState } from "react";
import { Link } from "react-router-dom";
import { api, formatBytes } from "../api";
import type { Artifacts, Asset, StageOutput } from "../types";
import { useAsync } from "../hooks";
import EmptyState, { ErrorBox, Spinner } from "../components/EmptyState";
import Icon from "../components/Icon";
import MediaPreview from "../components/MediaPreview";
import PageHeader from "../components/PageHeader";
import { ProjectSelect, useProjectChoice } from "../components/ProjectSelect";
import { ModeBadge, StatusBadge } from "../components/Status";

type Kind = "image" | "video" | "audio";

const CONFIG: Record<
  Kind,
  { eyebrow: string; title: string; description: string; stage: string; stageLabel: string; icon: string; empty: string }
> = {
  image: {
    eyebrow: "Generatsiya",
    title: "Rasm studiyasi",
    description:
      "Har bir kadr uchun kinematografik tasvir. Faqat tasdiqlangan bepul rasm API ishlatiladi; soxta rasm hech qachon ko'rsatilmaydi.",
    stage: "IMAGE_GENERATION",
    stageLabel: "Rasm generatsiyasi",
    icon: "image",
    empty: "Rasm hali yaratilmagan. Bepul rasm provayderi sozlangach, kadr tasvirlari shu yerda paydo bo'ladi.",
  },
  video: {
    eyebrow: "Montaj",
    title: "Video studiyasi",
    description:
      "Tayyor rasmlardan deterministik Ken Burns video yig'iladi. Bu AI video generatsiyasi emas va shunday belgilanadi.",
    stage: "VIDEO_GENERATION",
    stageLabel: "Video yig'ish",
    icon: "video",
    empty: "Video hali yig'ilmagan. Rasm generatsiyasi yakunlangach avtomatik yig'iladi.",
  },
  audio: {
    eyebrow: "Generatsiya",
    title: "Audio studiyasi",
    description:
      "Narratsiya bepul edge-tts orqali sintezlanadi; xizmat ishlamasa jim audio qo'shiladi.",
    stage: "AUDIO_GENERATION",
    stageLabel: "Audio generatsiyasi",
    icon: "audio",
    empty: "Audio hali yaratilmagan. Ssenariy narratsiyasi tayyor bo'lgach sintezlanadi.",
  },
};

export default function Studios({ kind }: { kind: Kind }) {
  const config = CONFIG[kind];
  const choice = useProjectChoice();
  const projectId = choice.selectedId;
  const [busy, setBusy] = useState(false);

  const artifacts = useAsync<Artifacts | null>(
    () => (projectId ? api.artifacts(projectId) : Promise.resolve(null)),
    [projectId],
  );
  const stage = useAsync<StageOutput | null>(
    () => (projectId ? api.stage(projectId, config.stage).catch(() => null) : Promise.resolve(null)),
    [projectId, config.stage],
  );

  const assets = (artifacts.data?.assets ?? []).filter((asset) => asset.kind === kind);
  const blocked = ["blocked", "failed"].includes(stage.data?.status ?? "");

  const retry = async () => {
    if (!projectId) return;
    if (!confirm(`${config.stageLabel} bosqichi qayta ishga tushirilsinmi? Keyingi bosqichlar ham yangilanadi.`))
      return;
    setBusy(true);
    try {
      await api.retryStage(projectId, config.stage);
      artifacts.reload();
      stage.reload();
    } catch (err) {
      alert(err instanceof Error ? err.message : "Qayta ishga tushirishda xatolik");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow={config.eyebrow}
        title={config.title}
        description={config.description}
        actions={
          <>
            <ProjectSelect choice={choice} />
            {projectId && (
              <Link to={`/projects/${projectId}`} className="btn">
                <Icon name="film" size={14} />
                Ish maydoni
              </Link>
            )}
          </>
        }
      />

      {choice.loading && <Spinner label="Loyihalar yuklanmoqda" />}
      {choice.error && <ErrorBox message={choice.error} retry={choice.reload} />}

      {!choice.loading && choice.projects.length === 0 && (
        <EmptyState
          icon={config.icon}
          title="Avval loyiha yarating"
          description="Generatsiya loyiha kadrlari asosida ishlaydi. Yangi loyiha yaratib, ish oqimini boshlang."
          action={
            <Link to="/new" className="btn btn-primary">
              Yangi loyiha
            </Link>
          }
        />
      )}

      {choice.selected && (
        <div className="grid gap-6 xl:grid-cols-[1.6fr_1fr]">
          <section className="space-y-4">
            <div className="panel panel-pad">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2">
                  <span className="flex h-8 w-8 items-center justify-center rounded-lg border border-ink-600 bg-ink-800 text-slate-300">
                    <Icon name={config.icon} size={16} />
                  </span>
                  <div>
                    <p className="text-sm font-medium text-slate-100">{config.stageLabel}</p>
                    <p className="text-[11px] text-slate-500">{choice.selected.title}</p>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge status={stage.data?.status ?? "pending"} />
                  <ModeBadge mode={stage.data?.mode} />
                </div>
              </div>

              {stage.data?.error && (
                <div className="mt-4 flex items-start gap-2 rounded-lg border border-amber/30 bg-amber/[0.06] px-3 py-2.5 text-xs leading-relaxed text-amber">
                  <Icon name="alert" size={15} className="mt-0.5 shrink-0" />
                  <p className="flex-1">{stage.data.error}</p>
                </div>
              )}

              {blocked && (
                <div className="mt-4 flex flex-wrap items-center gap-3 rounded-lg border border-ink-600 bg-ink-900/60 px-3 py-3">
                  <p className="flex-1 text-xs text-slate-400">
                    Provayder sozlamalarini tekshiring. Pullik xizmat avtomatik ishga tushmaydi.
                  </p>
                  <Link to="/providers" className="btn !px-3 !py-1.5 text-xs">
                    Provayderlar
                  </Link>
                  <button className="btn !px-3 !py-1.5 text-xs" disabled={busy} onClick={retry}>
                    <Icon name="refresh" size={13} />
                    Qayta urinish
                  </button>
                </div>
              )}
            </div>

            {artifacts.loading && <Spinner label="Aktivlar yuklanmoqda" />}
            {artifacts.error && <ErrorBox message={artifacts.error} retry={artifacts.reload} />}

            {kind === "image" ? (
              assets.length > 0 ? (
                <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                  {assets.map((asset) => (
                    <ImageCard key={asset.id} asset={asset} />
                  ))}
                </div>
              ) : (
                <EmptyState icon="image" title="Tasvir yo'q" description={config.empty} />
              )
            ) : assets.length > 0 ? (
              <div className="grid gap-4">
                {assets.map((asset) => (
                  <div key={asset.id} className="panel panel-pad space-y-3">
                    <div className="flex flex-wrap items-center gap-3">
                      <span className="flex h-8 w-8 items-center justify-center rounded-lg border border-ink-600 bg-ink-800 text-slate-400">
                        <Icon name={config.icon} size={15} />
                      </span>
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-xs font-medium text-slate-200">{asset.name}</p>
                        <p className="text-[10px] text-slate-500">
                          {asset.mime || "noma'lum"} · {formatBytes(asset.size_bytes)}
                        </p>
                      </div>
                      <ModeBadge mode={asset.mode} />
                      <a
                        href={asset.uri}
                        target="_blank"
                        rel="noreferrer"
                        className="btn !px-2.5 !py-1.5"
                        title="Yangi oynada ochish"
                      >
                        <Icon name="external" size={13} />
                      </a>
                    </div>
                    <MediaPreview asset={asset} />
                  </div>
                ))}
              </div>
            ) : (
              <EmptyState icon={config.icon} title="Fayl yo'q" description={config.empty} />
            )}
          </section>

          <aside className="space-y-4">
            <div className="panel panel-pad">
              <h2 className="text-sm font-semibold text-slate-100">Bosqich tafsilotlari</h2>
              <dl className="mt-3 space-y-2 text-xs">
                <InfoRow label="Holat" value={stage.data?.status ?? "pending"} />
                <InfoRow label="Rejim" value={stage.data?.mode ?? "—"} />
                <InfoRow label="Provayder" value={stage.data?.provider ?? "—"} />
                <InfoRow label="Model" value={stage.data?.model ?? "—"} />
                <InfoRow label="Urinishlar" value={String(stage.data?.attempts ?? 0)} />
                <InfoRow label="Topilgan fayl" value={String(assets.length)} />
              </dl>
            </div>

            <div className="panel panel-pad">
              <h2 className="text-sm font-semibold text-slate-100">Halollik qoidasi</h2>
              <p className="mt-2 text-[11px] leading-relaxed text-slate-500">
                Har bir natija rejim belgisi bilan ko'rsatiladi: <span className="text-mint">REAL FREE API</span>,{" "}
                <span className="text-accent-soft">DETERMINISTIK</span> yoki{" "}
                <span className="text-amber">OFFLINE SHABLON</span>. Offline shablon hech qachon real AI mahsuli
                sifatida taqdim etilmaydi.
              </p>
              <Link to="/usage" className="mt-3 inline-flex text-[11px] text-accent-soft hover:text-white">
                Xarajat va kvotani ko'rish
              </Link>
            </div>

            {artifacts.data && (
              <div className="panel panel-pad">
                <h2 className="text-sm font-semibold text-slate-100">Loyiha aktivlari</h2>
                <div className="mt-3 grid grid-cols-2 gap-2 text-xs">
                  <MiniStat label="Sahnalar" value={artifacts.data.scenes.length} />
                  <MiniStat label="Kadrlar" value={artifacts.data.shots.length} />
                  <MiniStat label="Personajlar" value={artifacts.data.characters.length} />
                  <MiniStat label="Aktivlar" value={artifacts.data.assets.length} />
                </div>
              </div>
            )}
          </aside>
        </div>
      )}
    </div>
  );
}

function ImageCard({ asset }: { asset: Asset }) {
  return (
    <div className="group overflow-hidden rounded-xl border border-ink-600/70 bg-ink-900/60">
      <div className="aspect-video w-full overflow-hidden bg-ink-800">
        <img
          src={asset.uri}
          alt={asset.name}
          className="h-full w-full object-cover transition duration-300 group-hover:scale-[1.03]"
        />
      </div>
      <div className="flex items-center gap-2 px-3 py-2.5">
        <div className="min-w-0 flex-1">
          <p className="truncate text-xs font-medium text-slate-200">{asset.name}</p>
          <p className="text-[10px] text-slate-500">{formatBytes(asset.size_bytes)}</p>
        </div>
        <ModeBadge mode={asset.mode} />
      </div>
    </div>
  );
}

function InfoRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between gap-3">
      <dt className="text-slate-500">{label}</dt>
      <dd className="mono truncate text-slate-300">{value}</dd>
    </div>
  );
}

function MiniStat({ label, value }: { label: string; value: number }) {
  return (
    <div className="rounded-lg border border-ink-700/60 px-3 py-2">
      <p className="text-[10px] uppercase tracking-wider text-slate-500">{label}</p>
      <p className="mono mt-1 text-base font-semibold text-slate-200">{value}</p>
    </div>
  );
}
