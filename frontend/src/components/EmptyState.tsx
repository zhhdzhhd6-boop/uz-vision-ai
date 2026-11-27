import type { ReactNode } from "react";
import Icon from "./Icon";

export default function EmptyState({
  icon = "spark",
  title,
  description,
  action,
}: {
  icon?: string;
  title: string;
  description?: string;
  action?: ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-ink-600 px-6 py-14 text-center">
      <div className="mb-4 flex h-11 w-11 items-center justify-center rounded-xl border border-ink-600 bg-ink-800 text-slate-400">
        <Icon name={icon} size={20} />
      </div>
      <p className="text-sm font-medium text-slate-200">{title}</p>
      {description && <p className="mt-1 max-w-md text-sm text-slate-500">{description}</p>}
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}

export function Spinner({ label = "Yuklanmoqda" }: { label?: string }) {
  return (
    <div className="flex items-center gap-3 py-10 text-sm text-slate-400">
      <span className="h-4 w-4 animate-spin rounded-full border-2 border-ink-600 border-t-accent" />
      {label}...
    </div>
  );
}

export function ErrorBox({ message, retry }: { message: string; retry?: () => void }) {
  return (
    <div className="rounded-xl border border-coral/30 bg-coral/5 px-4 py-3 text-sm text-coral">
      <div className="flex items-start gap-2">
        <Icon name="alert" size={16} className="mt-0.5 shrink-0" />
        <div className="flex-1">{message}</div>
        {retry && (
          <button className="btn btn-ghost !px-2 !py-1 text-xs" onClick={retry}>
            Qayta urinish
          </button>
        )}
      </div>
    </div>
  );
}
