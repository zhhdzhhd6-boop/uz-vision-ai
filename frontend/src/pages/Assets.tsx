import { useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api, formatBytes } from "../api";
import type { Artifacts, Asset } from "../types";
import { useAsync } from "../hooks";
import EmptyState, { ErrorBox, Spinner } from "../components/EmptyState";
import Icon from "../components/Icon";
import MediaPreview from "../components/MediaPreview";
import PageHeader from "../components/PageHeader";
import { ProjectSelect, useProjectChoice } from "../components/ProjectSelect";
import { ModeBadge } from "../components/Status";

const TABS = [
  { value: "all", label: "Barchasi", icon: "assets" },
  { value: "image", label: "Rasmlar", icon: "image" },
  { value: "video", label: "Videolar", icon: "video" },
  { value: "audio", label: "Audio", icon: "audio" },
  { value: "other", label: "Boshqa", icon: "database" },
];

function iconFor(kind: string): string {
  if (kind === "image" || kind === "video" || kind === "audio") return kind;
  return "database";
}

export default function Assets() {
  const choice = useProjectChoice();
  const projectId = choice.selectedId;
  const [tab, setTab] = useState("all");
  const [uploadKind, setUploadKind] = useState("image");
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  const artifacts = useAsync<Artifacts | null>(
    () => (projectId ? api.artifacts(projectId) : Promise.resolve(null)),
    [projectId],
  );

  const list = artifacts.data?.assets ?? [];
  const filtered = useMemo(() => {
    if (tab === "all") return list;
    if (tab === "other") return list.filter((asset) => !["image", "video", "audio"].includes(asset.kind));
    return list.filter((asset) => asset.kind === tab);
  }, [list, tab]);

  const totalSize = list.reduce((sum, asset) => sum + (asset.size_bytes || 0), 0);

  const upload = async () => {
    if (!projectId || !file) return;
    setBusy(true);
    setUploadError(null);
    try {
      await api.uploadAsset(projectId, uploadKind, file);
      setFile(null);
      if (fileRef.current) fileRef.current.value = "";
      artifacts.reload();
    } catch (err) {
      setUploadError(err instanceof Error ? err.message : "Faylni yuklab bo'lmadi");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Kutubxona"
        title="Aktivlar kutubxonasi"
        description="Loyiha doirasida yaratilgan barcha rasm, video va audio fayllar. Har bir fayl qaysi rejimda yaratilgani aniq ko'rsatiladi."
        actions={<ProjectSelect choice={choice} />}
      />

      {choice.loading && <Spinner label="Loyihalar yuklanmoqda" />}
      {choice.error && <ErrorBox message={choice.error} retry={choice.reload} />}

      {!choice.loading && choice.projects.length === 0 && (
        <EmptyState
          icon="assets"
          title="Aktivlar hali yo'q"
          description="Loyiha yarating — generatsiya bosqichlarida yaratilgan fayllar shu kutubxonada to'planadi."
          action={
            <Link to="/new" className="btn btn-primary">
              Yangi loyiha
            </Link>
          }
        />
      )}

      {choice.selected && (
        <div className="space-y-4">
          <div className="panel panel-pad">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-sm font-semibold text-slate-100">Fayl yuklash</h2>
                <p className="mt-0.5 text-[11px] text-slate-500">
                  Faqat rasm, video va audio. Hajm, MIME turi va fayl imzosi serverda tekshiriladi.
                </p>
              </div>
              <span className="chip !py-0.5 text-[10px]">
                <Icon name="lock" size={11} />
                Xavfsiz yuklash
              </span>
            </div>
            <div className="mt-3 flex flex-wrap items-end gap-3">
              <div>
                <label className="label" htmlFor="upload-kind">
                  Turi
                </label>
                <select
                  id="upload-kind"
                  className="input !py-2"
                  value={uploadKind}
                  onChange={(event) => {
                    setUploadKind(event.target.value);
                    setFile(null);
                    if (fileRef.current) fileRef.current.value = "";
                  }}
                >
                  <option value="image">Rasm</option>
                  <option value="video">Video</option>
                  <option value="audio">Audio</option>
                </select>
              </div>
              <div className="min-w-[220px] flex-1">
                <label className="label" htmlFor="upload-file">
                  Fayl
                </label>
                <input
                  id="upload-file"
                  ref={fileRef}
                  type="file"
                  className="input !py-1.5 text-xs file:mr-3 file:rounded-md file:border-0 file:bg-ink-700 file:px-2.5 file:py-1 file:text-xs file:text-slate-200"
                  accept={
                    uploadKind === "image"
                      ? "image/png,image/jpeg,image/webp"
                      : uploadKind === "video"
                        ? "video/mp4,video/webm,video/quicktime"
                        : "audio/mpeg,audio/wav,audio/ogg,audio/webm"
                  }
                  onChange={(event) => setFile(event.target.files?.[0] ?? null)}
                />
              </div>
              <button className="btn btn-primary" type="button" onClick={upload} disabled={busy || !file}>
                <Icon name="plus" size={14} />
                {busy ? "Yuklanmoqda..." : "Yuklash"}
              </button>
            </div>
            {uploadError && (
              <div className="mt-3">
                <ErrorBox message={uploadError} />
              </div>
            )}
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap gap-1.5">
              {TABS.map((item) => {
                const count =
                  item.value === "all"
                    ? list.length
                    : item.value === "other"
                      ? list.filter((asset) => !["image", "video", "audio"].includes(asset.kind)).length
                      : list.filter((asset) => asset.kind === item.value).length;
                return (
                  <button
                    key={item.value}
                    type="button"
                    className={`chip ${tab === item.value ? "!border-accent/60 !bg-accent/15 !text-white" : ""}`}
                    onClick={() => setTab(item.value)}
                  >
                    <Icon name={item.icon} size={12} />
                    {item.label}
                    <span className="mono text-[10px] text-slate-500">{count}</span>
                  </button>
                );
              })}
            </div>
            <p className="text-[11px] text-slate-500">
              Jami: <span className="mono text-slate-300">{list.length}</span> fayl ·{" "}
              <span className="mono text-slate-300">{formatBytes(totalSize)}</span>
            </p>
          </div>

          {artifacts.loading && <Spinner label="Aktivlar yuklanmoqda" />}
          {artifacts.error && <ErrorBox message={artifacts.error} retry={artifacts.reload} />}

          {!artifacts.loading && filtered.length === 0 && (
            <EmptyState
              icon="assets"
              title="Bu turkumda fayl yo'q"
              description={
                list.length === 0
                  ? "Generatsiya bosqichlari hali fayl yaratmagan. Bepul provayder sozlangach aktivlar paydo bo'ladi."
                  : "Boshqa turkumni tanlab ko'ring."
              }
            />
          )}

          {filtered.some((asset) => asset.kind === "image") ? (
            <div className="grid gap-4">
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
                {filtered
                  .filter((asset) => asset.kind === "image")
                  .map((asset) => (
                    <div
                      key={asset.id}
                      className="group overflow-hidden rounded-xl border border-ink-600/70 bg-ink-900/60"
                    >
                      <a href={asset.uri} target="_blank" rel="noreferrer" className="block aspect-video bg-ink-800">
                        <img
                          src={asset.uri}
                          alt={asset.name}
                          className="h-full w-full object-cover transition duration-300 group-hover:scale-[1.03]"
                        />
                      </a>
                      <div className="flex items-center gap-2 px-3 py-2.5">
                        <p className="min-w-0 flex-1 truncate text-xs text-slate-200">{asset.name}</p>
                        <ModeBadge mode={asset.mode} />
                      </div>
                    </div>
                  ))}
              </div>
            </div>
          ) : null}

          {filtered.some((asset) => asset.kind !== "image") && (
            <div className="panel divide-y divide-ink-700/60">
              {filtered
                .filter((asset) => asset.kind !== "image")
                .map((asset) => (
                  <AssetRow key={asset.id} asset={asset} />
                ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function AssetRow({ asset }: { asset: Asset }) {
  const playable = asset.kind === "video" || asset.kind === "audio";
  return (
    <div className="px-5 py-3">
      <div className="flex flex-wrap items-center gap-3">
        <span className="flex h-9 w-9 items-center justify-center rounded-lg border border-ink-600 bg-ink-800 text-slate-400">
          <Icon name={iconFor(asset.kind)} size={16} />
        </span>
        <div className="min-w-0 flex-1">
          <p className="truncate text-xs font-medium text-slate-200">{asset.name}</p>
          <p className="text-[10px] text-slate-500">
            {asset.kind} · {asset.mime || "noma'lum"} · {formatBytes(asset.size_bytes)}
          </p>
        </div>
        <ModeBadge mode={asset.mode} />
        <span className="chip !py-0.5 text-[10px]">{asset.status}</span>
        <a href={asset.uri} target="_blank" rel="noreferrer" className="btn !px-2.5 !py-1.5" title="Ochish">
          <Icon name="external" size={13} />
        </a>
      </div>
      {playable && (
        <div className="mt-3">
          <MediaPreview asset={asset} maxHeight="18rem" />
        </div>
      )}
    </div>
  );
}
