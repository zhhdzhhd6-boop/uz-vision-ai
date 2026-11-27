import { FormEvent, useState } from "react";
import { api, formatDate } from "../api";
import { useAsync } from "../hooks";
import { ErrorBox, Spinner } from "../components/EmptyState";
import Icon from "../components/Icon";
import PageHeader from "../components/PageHeader";
import { ProjectSelect, useProjectChoice } from "../components/ProjectSelect";

const PRINCIPLES = [
  {
    icon: "lock",
    title: "Kalitlar faqat serverda",
    text: "Provayder API kalitlari server muhit o'zgaruvchilarida saqlanadi. Brauzerga, API javoblariga yoki loglarga hech qachon chiqarilmaydi.",
  },
  {
    icon: "shield",
    title: "Moliyaviy qulf",
    text: "Pullik chaqiruvlar policy gate orqali backend darajasida rad etiladi. Byudjet $0 va brauzerdan oshirib bo'lmaydi.",
  },
  {
    icon: "alert",
    title: "Halol rejim belgisi",
    text: "Offline shablon va deterministik natijalar real AI sifatida ko'rsatilmaydi. Har bir bosqich o'z rejimini ochiq e'lon qiladi.",
  },
  {
    icon: "key",
    title: "Sessiya himoyasi",
    text: "Token HMAC bilan imzolanadi, muddati serverda tekshiriladi. 401 javobida brauzer sessiyani tozalaydi.",
  },
];

export default function Security() {
  const policy = useAsync(() => api.policy(), []);
  const choice = useProjectChoice();
  const approvals = useAsync(
    () => (choice.selectedId ? api.approvals(choice.selectedId) : Promise.resolve([])),
    [choice.selectedId],
  );
  const [scope, setScope] = useState("paid_provider_test");
  const [amount, setAmount] = useState(0);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (!choice.selectedId) return;
    setBusy(true);
    try {
      await api.requestApproval(choice.selectedId, scope, amount, note);
      setNote("");
      setAmount(0);
      approvals.reload();
    } catch (err) {
      alert(err instanceof Error ? err.message : "Tasdiq so'rovini yuborib bo'lmadi");
    } finally {
      setBusy(false);
    }
  };

  const flags = policy.data?.flags ?? {};
  const sample = (key: string) => {
    const value = flags[key];
    if (typeof value !== "boolean") return "—";
    return value ? "RUXSAT" : "BLOKLANGAN";
  };
  const sampleTone = (key: string) => {
    const value = flags[key];
    if (typeof value !== "boolean") return "text-slate-300";
    const negative = key.includes("PAID") || key.includes("UNVERIFIED");
    if (negative) return value ? "text-coral" : "text-mint";
    return value ? "text-mint" : "text-amber";
  };

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Tizim"
        title="Xavfsizlik"
        description="Maxfiylik, moliyaviy qulf va tasdiqlash oqimi. Ushbu platforma hech qanday ruxsatsiz to'lov yoki kalit oshkorligiga yo'l qo'ymaydi."
        actions={<ProjectSelect choice={choice} />}
      />

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {PRINCIPLES.map((item) => (
          <div key={item.title} className="panel panel-pad">
            <span className="flex h-9 w-9 items-center justify-center rounded-lg border border-ink-600 bg-ink-800 text-accent-soft">
              <Icon name={item.icon} size={17} />
            </span>
            <p className="mt-3 text-sm font-medium text-slate-100">{item.title}</p>
            <p className="mt-1 text-[11px] leading-relaxed text-slate-500">{item.text}</p>
          </div>
        ))}
      </div>

      <div className="grid gap-6 xl:grid-cols-[1fr_1.3fr]">
        <section className="panel panel-pad">
          <h2 className="text-sm font-semibold text-slate-100">Policy gate sinovi</h2>
          <p className="mt-1 text-[11px] leading-relaxed text-slate-500">
            Quyidagi qiymatlar real backend siyosat tekshiruvidan olinadi. Ular pullik chaqiruvlar
            qanday rad etilishini ko'rsatadi.
          </p>
          {policy.loading && <Spinner label="Siyosat" />}
          {policy.error && <ErrorBox message={policy.error} retry={policy.reload} />}
          <div className="mt-4 space-y-2">
            {[
              ["SAMPLE_FREE_CALL", "Tasdiqlangan bepul chaqiruv"],
              ["SAMPLE_PAID_CALL", "Pullik chaqiruv (byudjet $0)"],
              ["SAMPLE_UNVERIFIED_CALL", "Tasdiqlanmagan tarif"],
            ].map(([key, label]) => (
              <div
                key={key}
                className="flex items-center justify-between gap-3 rounded-lg border border-ink-700/60 px-3 py-2.5"
              >
                <div>
                  <p className="text-xs text-slate-200">{label}</p>
                  <p className="mono text-[10px] text-slate-600">{key}</p>
                </div>
                <span className={`mono text-[11px] font-semibold ${sampleTone(key)}`}>{sample(key)}</span>
              </div>
            ))}
          </div>
          {policy.data?.note && (
            <p className="mt-4 text-[11px] leading-relaxed text-slate-500">{policy.data.note}</p>
          )}
        </section>

        <section className="panel">
          <div className="border-b border-ink-700/70 px-5 py-4">
            <h2 className="text-sm font-semibold text-slate-100">Tasdiq so'rovlari</h2>
            <p className="mt-0.5 text-[11px] leading-relaxed text-slate-500">
              Tasdiq faqat yozib olinadi. Bu versiyada pullik bajarish adapteri ulanmagan, shuning uchun
              tasdiq avtomatik to'lovga olib kelmaydi.
            </p>
          </div>

          {!choice.selected ? (
            <p className="px-5 py-8 text-center text-xs text-slate-500">Loyiha tanlang.</p>
          ) : (
            <>
              <form onSubmit={submit} className="grid gap-3 border-b border-ink-700/60 px-5 py-4 sm:grid-cols-[1fr_120px]">
                <div>
                  <label className="label" htmlFor="scope">
                    Qamrov
                  </label>
                  <input id="scope" className="input" value={scope} onChange={(event) => setScope(event.target.value)} />
                </div>
                <div>
                  <label className="label" htmlFor="amount">
                    Summa (USD)
                  </label>
                  <input
                    id="amount"
                    type="number"
                    min={0}
                    step={0.01}
                    className="input"
                    value={amount}
                    onChange={(event) => setAmount(Number(event.target.value))}
                  />
                </div>
                <div className="sm:col-span-2">
                  <label className="label" htmlFor="note">
                    Izoh
                  </label>
                  <input
                    id="note"
                    className="input"
                    placeholder="Nima uchun tasdiq so'ralmoqda?"
                    value={note}
                    onChange={(event) => setNote(event.target.value)}
                  />
                </div>
                <div className="sm:col-span-2 flex justify-end">
                  <button className="btn btn-primary" type="submit" disabled={busy || !scope.trim()}>
                    {busy ? "Yuborilmoqda..." : "Tasdiq so'rash"}
                  </button>
                </div>
              </form>

              <div className="divide-y divide-ink-700/50">
                {approvals.loading && <div className="px-5"><Spinner label="Tasdiqlar" /></div>}
                {approvals.error && (
                  <div className="p-4">
                    <ErrorBox message={approvals.error} retry={approvals.reload} />
                  </div>
                )}
                {(approvals.data ?? []).length === 0 && !approvals.loading && (
                  <p className="px-5 py-8 text-center text-xs text-slate-500">Tasdiq so'rovlari yo'q.</p>
                )}
                {(approvals.data ?? []).map((item) => (
                  <div key={item.id} className="flex flex-wrap items-center gap-2 px-5 py-3">
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-xs text-slate-200">{item.scope}</p>
                      <p className="text-[10px] text-slate-500">{formatDate(item.created_at)}</p>
                    </div>
                    <span className="mono text-[11px] text-slate-300">${item.amount_usd.toFixed(2)}</span>
                    <span
                      className={`chip !py-0.5 text-[10px] ${
                        item.status === "approved"
                          ? "!border-mint/30 !text-mint"
                          : item.status === "rejected"
                            ? "!border-coral/30 !text-coral"
                            : ""
                      }`}
                    >
                      {item.status}
                    </span>
                  </div>
                ))}
              </div>
            </>
          )}
        </section>
      </div>
    </div>
  );
}
