const JOB_LABELS: Record<string, string> = {
  draft: "Qoralama",
  idle: "Tayyor",
  queued: "Navbatda",
  running: "Ishlamoqda",
  paused: "To'xtatilgan",
  waiting_for_free_quota: "Bepul kvota kutilmoqda",
  completed: "Yakunlangan",
  failed: "Xato",
  cancelled: "Bekor qilingan",
};

const STEP_LABELS: Record<string, string> = {
  pending: "Kutilmoqda",
  running: "Bajarilmoqda",
  completed: "Bajarildi",
  blocked: "Bloklangan",
  failed: "Xato",
};

const STATUS_STYLES: Record<string, string> = {
  draft: "border-ink-600 bg-ink-800 text-slate-400",
  idle: "border-ink-600 bg-ink-800 text-slate-300",
  queued: "border-accent/40 bg-accent/10 text-accent-soft",
  running: "border-accent/50 bg-accent/15 text-accent-soft",
  paused: "border-amber/40 bg-amber/10 text-amber",
  waiting_for_free_quota: "border-amber/40 bg-amber/10 text-amber",
  pending: "border-ink-600 bg-ink-800 text-slate-400",
  completed: "border-mint/40 bg-mint/10 text-mint",
  blocked: "border-amber/40 bg-amber/10 text-amber",
  failed: "border-coral/40 bg-coral/10 text-coral",
  cancelled: "border-ink-600 bg-ink-800 text-slate-400",
};

export function statusLabel(status: string | null | undefined): string {
  if (!status) return "—";
  return JOB_LABELS[status] ?? STEP_LABELS[status] ?? status;
}

export function StatusBadge({ status, pulse = false }: { status: string | null | undefined; pulse?: boolean }) {
  const key = status ?? "idle";
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-medium ${
        STATUS_STYLES[key] ?? STATUS_STYLES.idle
      }`}
    >
      <span
        className={`h-1.5 w-1.5 rounded-full bg-current ${key === "running" || pulse ? "pulse-dot" : ""}`}
      />
      {statusLabel(status)}
    </span>
  );
}

const MODE_STYLES: Record<string, { label: string; className: string; hint: string }> = {
  real_free_api: {
    label: "REAL FREE API",
    className: "border-mint/40 bg-mint/10 text-mint",
    hint: "Bu natija haqiqiy bepul bulut API orqali yaratilgan.",
  },
  deterministic: {
    label: "DETERMINISTIK",
    className: "border-accent/40 bg-accent/10 text-accent-soft",
    hint: "Bu bosqich AI emas, balki ichki rejalashtiruvchi tomonidan hisoblandi.",
  },
  offline_template: {
    label: "OFFLINE SHABLON",
    className: "border-amber/40 bg-amber/10 text-amber",
    hint: "Diqqat: bu matn real AI emas, deterministik offline shablon.",
  },
  offline_template_fallback: {
    label: "OFFLINE FALLBACK",
    className: "border-amber/40 bg-amber/10 text-amber",
    hint: "Provayder JSON javobi yaroqsiz bo'ldi; offline shablon ishlatildi. Real AI natijasi emas.",
  },
};

export function ModeBadge({ mode }: { mode: string | null | undefined }) {
  if (!mode) return null;
  const item = MODE_STYLES[mode] ?? {
    label: mode.toUpperCase(),
    className: "border-ink-600 bg-ink-800 text-slate-300",
    hint: mode,
  };
  return (
    <span
      title={item.hint}
      className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 text-[10px] font-semibold tracking-wide ${item.className}`}
    >
      {item.label}
    </span>
  );
}

export function ProgressBar({ value, total }: { value: number; total: number }) {
  const percent = total > 0 ? Math.min(100, Math.round((value / total) * 100)) : 0;
  return (
    <div className="h-1.5 w-full overflow-hidden rounded-full bg-ink-700">
      <div
        className="h-full rounded-full bg-gradient-to-r from-accent-dark to-accent transition-all"
        style={{ width: `${percent}%` }}
      />
    </div>
  );
}
