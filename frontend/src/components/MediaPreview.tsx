import type { Asset } from "../types";

export default function MediaPreview({
  asset,
  maxHeight = "22rem",
}: {
  asset: Asset;
  maxHeight?: string;
}) {
  if (asset.kind === "video") {
    return (
      <video
        controls
        playsInline
        preload="metadata"
        src={asset.uri}
        className="w-full rounded-lg border border-ink-700 bg-black"
        style={{ maxHeight }}
      />
    );
  }
  if (asset.kind === "audio") {
    return <audio controls preload="metadata" src={asset.uri} className="w-full" />;
  }
  return (
    <img
      src={asset.uri}
      alt={asset.name}
      className="w-full rounded-lg border border-ink-700 object-cover"
      style={{ maxHeight }}
    />
  );
}
