import { useState } from "react";
import { api, formatDate } from "../api";
import type { Credential, Provider, ProviderDetection } from "../types";
import { useAsync } from "../hooks";
import { ErrorBox, Spinner } from "../components/EmptyState";
import Icon from "../components/Icon";

const PROVIDERS = [
  {
    name: "groq",
    label: "Groq",
    keys: [{ name: "api_key", label: "API kalit", placeholder: "gsk_..." }],
    hint: "https://console.groq.com/keys",
    docs: "https://console.groq.com/docs/rate-limits",
  },
  {
    name: "gemini",
    label: "Google Gemini",
    keys: [{ name: "api_key", label: "API kalit", placeholder: "AIza..." }],
    hint: "https://aistudio.google.com/app/apikey",
    docs: "https://ai.google.dev/gemini-api/docs/pricing",
  },
  {
    name: "openrouter",
    label: "OpenRouter",
    keys: [{ name: "api_key", label: "API kalit", placeholder: "sk-or-..." }],
    hint: "https://openrouter.ai/keys",
    docs: "https://openrouter.ai/docs/api-reference/overview",
  },
  {
    name: "cloudflare",
    label: "Cloudflare Workers AI",
    keys: [
      { name: "api_key", label: "API token", placeholder: "Cloudflare token" },
      { name: "account_id", label: "Account ID", placeholder: "32-chi belgili ID" },
    ],
    hint: "https://dash.cloudflare.com/profile/api-tokens",
    docs: "https://developers.cloudflare.com/workers-ai/platform/pricing/",
  },
];

export default function Credentials() {
  const credentials = useAsync(() => api.credentials(), []);
  const providers = useAsync(() => api.providers(), []);
  const [drafts, setDrafts] = useState<Record<string, string>>({});
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState<string | null>(null);
  const [message, setMessage] = useState<{ tone: "ok" | "error"; text: string } | null>(null);
  const [custom, setCustom] = useState({
    name: "",
    display_name: "",
    base_url: "",
    model: "",
    api_key: "",
    note: "",
    modality: "text",
  });
  const [quick, setQuick] = useState({ base_url: "", api_key: "", account_id: "" });
  const [detection, setDetection] = useState<ProviderDetection | null>(null);

  const list = credentials.data ?? [];
  const customProviders = (providers.data ?? []).filter((provider) => provider.category === "custom");
  const builtInCount = (providers.data ?? []).filter((provider) => provider.category !== "custom").length;

  const reloadAll = () => {
    credentials.reload();
    providers.reload();
  };

  const valueFor = (provider: string, keyName: string) => drafts[`${provider}:${keyName}`] ?? "";
  const setValue = (provider: string, keyName: string, value: string) =>
    setDrafts((current) => ({ ...current, [`${provider}:${keyName}`]: value }));
  const noteFor = (provider: string) => notes[provider] ?? "";
  const setNote = (provider: string, value: string) =>
    setNotes((current) => ({ ...current, [provider]: value }));

  const isSaved = (provider: string, keyName: string) =>
    list.some((item) => item.provider === provider && item.key_name === keyName);

  const save = async (provider: string, keyName: string) => {
    const value = valueFor(provider, keyName).trim();
    if (value.length < 8) {
      setMessage({ tone: "error", text: "Kalit kamida 8 belgidan iborat bo'lishi kerak." });
      return;
    }
    setBusy(`${provider}:${keyName}`);
    setMessage(null);
    try {
      await api.saveCredential(provider, keyName, value, noteFor(provider));
      setValue(provider, keyName, "");
      setMessage({ tone: "ok", text: "Kalit shifrlanib saqlandi. Endi provayder ishlatilishi mumkin." });
      reloadAll();
    } catch (err) {
      setMessage({ tone: "error", text: err instanceof Error ? err.message : "Kalitni saqlab bo'lmadi" });
    } finally {
      setBusy(null);
    }
  };

  const remove = async (item: Credential) => {
    if (!window.confirm(`${item.provider} kalitini o'chirasizmi?`)) return;
    setBusy(item.id);
    try {
      await api.deleteCredential(item.id);
      reloadAll();
      setMessage({ tone: "ok", text: "Kalit o'chirildi." });
    } catch (err) {
      setMessage({ tone: "error", text: err instanceof Error ? err.message : "Kalitni o'chirib bo'lmadi" });
    } finally {
      setBusy(null);
    }
  };

  const test = async (provider: string) => {
    setBusy(`test:${provider}`);
    setMessage(null);
    try {
      const result = await api.testCredential(provider);
      setMessage({
        tone: result.ok ? "ok" : "error",
        text: result.ok ? `${provider}: ${result.detail}` : `${provider}: ${result.detail}`,
      });
    } catch (err) {
      setMessage({ tone: "error", text: err instanceof Error ? err.message : "Tekshirib bo'lmadi" });
    } finally {
      setBusy(null);
    }
  };

  const createCustom = async () => {
    if (!custom.name.trim() || !custom.base_url.trim() || !custom.model.trim()) {
      setMessage({ tone: "error", text: "Nom, base URL va model majburiy." });
      return;
    }
    setBusy("custom:create");
    setMessage(null);
    try {
      await api.createCustomProvider({
        name: custom.name.trim(),
        display_name: custom.display_name.trim(),
        base_url: custom.base_url.trim(),
        model: custom.model.trim(),
        modality: custom.modality,
        api_key: custom.api_key.trim(),
        note: custom.note.trim(),
      });
      setCustom({ name: "", display_name: "", base_url: "", model: "", api_key: "", note: "", modality: "text" });
      setMessage({ tone: "ok", text: "Provayder qo'shildi. Uni ishlatish uchun modelni bepul deb belgilang." });
      reloadAll();
    } catch (err) {
      setMessage({ tone: "error", text: err instanceof Error ? err.message : "Provayder qo'shilmadi" });
    } finally {
      setBusy(null);
    }
  };

  const refreshCustomModels = async (provider: Provider) => {
    setBusy(`custom:refresh:${provider.id}`);
    setMessage(null);
    try {
      await api.refreshCustomProvider(provider.id);
      setMessage({ tone: "ok", text: `${provider.display_name}: model ro'yxati yangilandi.` });
      reloadAll();
    } catch (err) {
      setMessage({ tone: "error", text: err instanceof Error ? err.message : "Modellarni yangilab bo'lmadi" });
    } finally {
      setBusy(null);
    }
  };

  const changePrimaryModel = async (provider: string, model: string) => {
    setBusy(`primary:${provider}`);
    setMessage(null);
    try {
      await api.setPrimaryModel(provider, model);
      setMessage({ tone: "ok", text: `${provider}: asosiy model ${model} ga o'zgartirildi.` });
      reloadAll();
    } catch (err) {
      setMessage({ tone: "error", text: err instanceof Error ? err.message : "Modelni o'zgartirib bo'lmadi" });
    } finally {
      setBusy(null);
    }
  };

  const changeCustomModel = async (provider: Provider, model: string) => {
    setBusy(`custom:model:${provider.id}`);
    setMessage(null);
    try {
      await api.updateCustomProvider(provider.id, { model });
      setMessage({ tone: "ok", text: `${provider.display_name}: asosiy model ${model} ga o'zgartirildi.` });
      reloadAll();
    } catch (err) {
      setMessage({ tone: "error", text: err instanceof Error ? err.message : "Modelni o'zgartirib bo'lmadi" });
    } finally {
      setBusy(null);
    }
  };

  const toggleCustom = async (provider: Provider) => {
    setBusy(`custom:toggle:${provider.id}`);
    try {
      await api.updateCustomProvider(provider.id, { enabled: !provider.enabled });
      reloadAll();
    } catch (err) {
      setMessage({ tone: "error", text: err instanceof Error ? err.message : "Holatni o'zgartirib bo'lmadi" });
    } finally {
      setBusy(null);
    }
  };

  const removeCustom = async (provider: Provider) => {
    if (!window.confirm(`${provider.display_name} provayderini o'chirasizmi?`)) return;
    setBusy(`custom:delete:${provider.id}`);
    try {
      await api.deleteCustomProvider(provider.id);
      setMessage({ tone: "ok", text: "Provayder o'chirildi." });
      reloadAll();
    } catch (err) {
      setMessage({ tone: "error", text: err instanceof Error ? err.message : "O'chirib bo'lmadi" });
    } finally {
      setBusy(null);
    }
  };

  const testCustom = async (provider: Provider) => {
    setBusy(`custom:test:${provider.id}`);
    setMessage(null);
    try {
      const result = await api.testCustomProvider(provider.id);
      setMessage({ tone: result.ok ? "ok" : "error", text: `${provider.display_name}: ${result.detail}` });
    } catch (err) {
      setMessage({ tone: "error", text: err instanceof Error ? err.message : "Tekshirib bo'lmadi" });
    } finally {
      setBusy(null);
    }
  };

  const runAutoConnect = async (save: boolean) => {
    if (!quick.base_url.trim() || quick.api_key.trim().length < 8) {
      setMessage({ tone: "error", text: "API URL va kamida 8 belgili API kalit kiriting." });
      return;
    }
    setBusy(save ? "quick:save" : "quick:detect");
    setMessage(null);
    try {
      const result = await api.autoConnectProvider({
        base_url: quick.base_url.trim(),
        api_key: quick.api_key.trim(),
        account_id: quick.account_id.trim(),
        save,
      });
      setDetection(result);
      setMessage({ tone: result.key_valid ? "ok" : "error", text: result.detail });
      setCustom((current) => ({
        ...current,
        name: result.kind === "custom" ? result.provider : current.name,
        display_name: result.display_name || current.display_name,
        base_url: result.base_url || current.base_url,
        model: result.model || current.model,
        modality: result.modality || current.modality,
      }));
      if (result.saved) {
        setQuick({ base_url: "", api_key: "", account_id: "" });
        reloadAll();
      }
    } catch (err) {
      setMessage({ tone: "error", text: err instanceof Error ? err.message : "Aniqlab bo'lmadi" });
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-[11px] uppercase tracking-wider text-slate-500">Sozlamalar</p>
          <h1 className="mt-1 text-xl font-semibold tracking-tight text-white">API kalitlar</h1>
          <p className="mt-1 max-w-2xl text-xs leading-relaxed text-slate-500">
            Kalitlar shu foydalanuvchi uchun shifrlanib saqlanadi. Brauzerga faqat oxirgi 4 belgisi ko'rinadi;
            to'liq qiymat hech qachon qaytarilmaydi. Kalit qo'shilsa, provayder avtomatik "SOZLANGAN" bo'ladi.
          </p>
        </div>
        <div className="flex gap-2">
          <span className="chip">{builtInCount} ta tayyor provayder</span>
          <span className="chip">{customProviders.length} ta o'zingiz qo'shgan</span>
          <button className="btn" onClick={reloadAll}>
            <Icon name="refresh" size={14} />
            Yangilash
          </button>
        </div>
      </div>

      {message && (
        <div
          className={`flex items-start gap-2 rounded-xl border px-4 py-3 text-xs leading-relaxed ${
            message.tone === "ok"
              ? "border-mint/30 bg-mint/[0.06] text-mint"
              : "border-coral/30 bg-coral/[0.06] text-coral"
          }`}
        >
          <Icon name={message.tone === "ok" ? "check" : "alert"} size={15} className="mt-0.5 shrink-0" />
          <p className="min-w-0 flex-1 break-words">{message.text}</p>
          <button className="shrink-0 opacity-60 hover:opacity-100" onClick={() => setMessage(null)} title="Yopish">
            <Icon name="x" size={14} />
          </button>
        </div>
      )}

      {credentials.loading && <Spinner label="Kalitlar yuklanmoqda" />}
      {credentials.error && <ErrorBox message={credentials.error} retry={credentials.reload} />}

      <section className="panel panel-pad">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <h2 className="text-sm font-semibold text-slate-100">Tezkor ulash (avtomatik aniqlash)</h2>
            <p className="mt-1 text-[11px] leading-relaxed text-slate-500">
              API URL va kalitni kiriting — tizim provayderni o'zi aniqlaydi, kalitni tekshiradi va mos modelni
              tanlaydi. Tayyor provayder (Groq, Gemini, OpenRouter, Cloudflare) bo'lsa kalit avtomatik saqlanadi;
              boshqa OpenAI-mos endpoint bo'lsa yangi provayder sifatida qo'shiladi.
            </p>
          </div>
          <span className="chip !py-0.5 text-[10px]">
            <Icon name="spark" size={11} />
            Avto
          </span>
        </div>

        <div className="mt-3 grid gap-2 sm:grid-cols-2">
          <input
            className="input text-xs sm:col-span-2"
            placeholder="API URL, masalan https://api.deepseek.com/v1 yoki https://api.groq.com/openai/v1"
            value={quick.base_url}
            onChange={(event) => setQuick((q) => ({ ...q, base_url: event.target.value }))}
          />
          <input
            className="input text-xs"
            type="password"
            autoComplete="off"
            placeholder="API kalit (sk-..., gsk_..., AIza...)"
            value={quick.api_key}
            onChange={(event) => setQuick((q) => ({ ...q, api_key: event.target.value }))}
          />
          <input
            className="input text-xs"
            placeholder="Account ID (faqat Cloudflare uchun, ixtiyoriy)"
            value={quick.account_id}
            onChange={(event) => setQuick((q) => ({ ...q, account_id: event.target.value }))}
          />
        </div>

        <div className="mt-3 flex flex-wrap items-center gap-2">
          <button
            className="btn btn-primary !px-3 !py-1.5 text-xs"
            onClick={() => runAutoConnect(true)}
            disabled={busy === "quick:save" || busy === "quick:detect"}
          >
            <Icon name="spark" size={13} />
            {busy === "quick:save" ? "Aniqlanmoqda va ulanmoqda..." : "Aniqlash va ulash"}
          </button>
          <button
            className="btn !px-3 !py-1.5 text-xs"
            onClick={() => runAutoConnect(false)}
            disabled={busy === "quick:save" || busy === "quick:detect"}
          >
            <Icon name="refresh" size={12} />
            {busy === "quick:detect" ? "Aniqlanmoqda..." : "Faqat aniqlash"}
          </button>
          <p className="text-[10px] text-slate-600">Kalit serverda shifrlanadi, brauzerga qaytarilmaydi.</p>
        </div>

        {detection && (
          <div className="mt-3 rounded-lg border border-ink-700/60 bg-ink-900/40 px-3 py-2.5 text-[11px]">
            <div className="flex flex-wrap items-center gap-2">
              <span className={`chip !py-0.5 text-[10px] ${detection.key_valid ? "!border-mint/30 text-mint" : "!border-coral/30 text-coral"}`}>
                {detection.key_valid ? "Kalit to'g'ri" : "Kalit rad etildi"}
              </span>
              <span className="chip !py-0.5 text-[10px]">
                {detection.kind === "builtin" ? "tayyor provayder" : detection.kind === "custom" ? "custom endpoint" : "aniqlanmadi"}
              </span>
              {detection.saved && <span className="chip !border-mint/30 !py-0.5 text-[10px] text-mint">Saqlangan</span>}
              {detection.requires.includes("account_id") && (
                <span className="chip !border-amber/30 !py-0.5 text-[10px] text-amber">Account ID kerak</span>
              )}
            </div>
            <dl className="mt-2 grid gap-1 sm:grid-cols-2">
              <div className="flex justify-between gap-3">
                <dt className="text-slate-500">Provayder</dt>
                <dd className="text-right text-slate-300">{detection.display_name || "—"}</dd>
              </div>
              <div className="flex justify-between gap-3">
                <dt className="text-slate-500">Model</dt>
                <dd className="mono truncate text-right text-slate-300">{detection.model || "—"}</dd>
              </div>
              <div className="flex justify-between gap-3 sm:col-span-2">
                <dt className="text-slate-500">Base URL</dt>
                <dd className="mono truncate text-right text-slate-300">{detection.base_url || "—"}</dd>
              </div>
              <div className="flex justify-between gap-3 sm:col-span-2">
                <dt className="text-slate-500">Modelllar</dt>
                <dd className="text-right text-slate-300">
                  {detection.models.length} ta
                  {Object.keys(detection.models_by_modality ?? {}).length > 0 && (
                    <span className="text-slate-500">
                      {" · "}
                      {Object.entries(detection.models_by_modality)
                        .map(([modality, models]) => `${modality}: ${models.length}`)
                        .join(", ")}
                    </span>
                  )}
                </dd>
              </div>
            </dl>
          </div>
        )}
      </section>

      <section className="panel panel-pad">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <h2 className="text-sm font-semibold text-slate-100">O'z provayderingizni qo'shish</h2>
            <p className="mt-1 text-[11px] leading-relaxed text-slate-500">
              Istalgan OpenAI-compatible endpoint (`/chat/completions`). Provayder ro'yxati cheklanmagan.
              Modelni o'zingiz bepul deb belgilaysiz; moliyaviy siyosat baribir serverda tekshiriladi.
            </p>
          </div>
          <span className="chip !py-0.5 text-[10px]">
            <Icon name="cloud" size={11} />
            Cheklanmagan
          </span>
        </div>

        <div className="mt-3 grid gap-2 sm:grid-cols-2">
          <input
            className="input text-xs"
            placeholder="Ichki nom (masalan, my-free-llm)"
            value={custom.name}
            onChange={(event) => setCustom((c) => ({ ...c, name: event.target.value }))}
          />
          <input
            className="input text-xs"
            placeholder="Ko'rsatiladigan nom (ixtiyoriy)"
            value={custom.display_name}
            onChange={(event) => setCustom((c) => ({ ...c, display_name: event.target.value }))}
          />
          <input
            className="input text-xs sm:col-span-2"
            placeholder="Base URL, masalan https://api.example.com/v1"
            value={custom.base_url}
            onChange={(event) => setCustom((c) => ({ ...c, base_url: event.target.value }))}
          />
          <input
            className="input text-xs"
            placeholder="Model ID, masalan llama-3.1-8b-instruct"
            value={custom.model}
            onChange={(event) => setCustom((c) => ({ ...c, model: event.target.value }))}
          />
          <select
            className="input text-xs"
            value={custom.modality}
            onChange={(event) => setCustom((c) => ({ ...c, modality: event.target.value }))}
          >
            <option value="text">matn</option>
            <option value="image">rasm</option>
          </select>
          <input
            className="input text-xs sm:col-span-2"
            type="password"
            autoComplete="off"
            placeholder="API kalit (ixtiyoriy, keyin ham kiritish mumkin)"
            value={custom.api_key}
            onChange={(event) => setCustom((c) => ({ ...c, api_key: event.target.value }))}
          />
          <input
            className="input text-xs sm:col-span-2"
            placeholder="Izoh (ixtiyoriy)"
            value={custom.note}
            onChange={(event) => setCustom((c) => ({ ...c, note: event.target.value }))}
          />
        </div>

        <div className="mt-3 flex flex-wrap items-center gap-2">
          <button
            className="btn btn-primary !px-3 !py-1.5 text-xs"
            onClick={createCustom}
            disabled={busy === "custom:create"}
          >
            <Icon name="plus" size={13} />
            {busy === "custom:create" ? "Qo'shilmoqda..." : "Provayder qo'shish"}
          </button>
          <p className="text-[10px] text-slate-600">
            Kalit serverda shifrlanadi. Pullik tarifni o'zingiz tasdiqlamaguningizcha tizim chaqirmaydi.
          </p>
        </div>

        {customProviders.length > 0 && (
          <div className="mt-4 divide-y divide-ink-700/50 rounded-lg border border-ink-700/60">
            {customProviders.map((provider) => (
              <div key={provider.id} className="flex flex-wrap items-center gap-3 px-3 py-2.5">
                <span
                  className={`flex h-8 w-8 items-center justify-center rounded-lg border ${
                    provider.configured
                      ? "border-mint/40 bg-mint/10 text-mint"
                      : "border-ink-600 bg-ink-800 text-slate-500"
                  }`}
                >
                  <Icon name="providers" size={15} />
                </span>
                <div className="min-w-0 flex-1">
                  <p className="truncate text-xs font-medium text-slate-200">{provider.display_name}</p>
                  <p className="truncate text-[10px] text-slate-500">
                    {provider.base_url} · {provider.models.length} ta model
                  </p>
                  {provider.models.length > 1 ? (
                    <select
                      className="input mt-1 max-w-full text-[11px]"
                      value={provider.models[0]?.model_id ?? ""}
                      onChange={(event) => changeCustomModel(provider, event.target.value)}
                      disabled={busy === `custom:model:${provider.id}`}
                      title="Asosiy modelni tanlash"
                    >
                      {provider.models.map((model) => (
                        <option key={model.model_id} value={model.model_id}>
                          {model.model_id}
                        </option>
                      ))}
                    </select>
                  ) : (
                    <p className="mono truncate text-[10px] text-slate-400">
                      {provider.models[0]?.model_id ?? "model yo'q"}
                    </p>
                  )}
                </div>
                <span className={`text-[10px] uppercase ${provider.enabled ? "text-mint" : "text-slate-500"}`}>
                  {provider.enabled ? "yoqilgan" : "o'chirilgan"}
                </span>
                <button
                  className="btn !px-2.5 !py-1 text-[11px]"
                  onClick={() => testCustom(provider)}
                  disabled={busy === `custom:test:${provider.id}` || !provider.configured}
                  title={provider.configured ? "Ulanishni tekshirish" : "Avval API kalit kiriting"}
                >
                  <Icon name="refresh" size={12} />
                  Tekshirish
                </button>
                <button
                  className="btn !px-2.5 !py-1 text-[11px]"
                  onClick={() => refreshCustomModels(provider)}
                  disabled={busy === `custom:refresh:${provider.id}` || !provider.configured}
                  title={provider.configured ? "Model ro'yxatini yangilash" : "Avval API kalit kiriting"}
                >
                  <Icon name="refresh" size={12} />
                  {busy === `custom:refresh:${provider.id}` ? "..." : "Modellar"}
                </button>
                <button
                  className="btn !px-2.5 !py-1 text-[11px]"
                  onClick={() => toggleCustom(provider)}
                  disabled={busy === `custom:toggle:${provider.id}`}
                >
                  {provider.enabled ? "O'chirish" : "Yoqish"}
                </button>
                <button
                  className="btn btn-ghost !px-2 !py-1 text-[11px]"
                  onClick={() => removeCustom(provider)}
                  disabled={busy === `custom:delete:${provider.id}`}
                  title="O'chirish"
                >
                  <Icon name="x" size={13} />
                </button>
              </div>
            ))}
          </div>
        )}
      </section>

      <div className="grid gap-4 lg:grid-cols-2">
        {PROVIDERS.map((provider) => {
          const saved = list.filter((item) => item.provider === provider.name);
          const registered = (providers.data ?? []).find((item) => item.name === provider.name);
          const modelIds = (registered?.models ?? []).map((model) => model.model_id);
          const primaryModel = modelIds[0] ?? "";
          return (
            <section key={provider.name} className="panel panel-pad">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <h2 className="text-sm font-semibold text-slate-100">{provider.label}</h2>
                  <a
                    href={provider.hint}
                    target="_blank"
                    rel="noreferrer"
                    className="mt-0.5 inline-flex items-center gap-1 text-[11px] text-accent hover:underline"
                  >
                    <Icon name="external" size={11} />
                    Kalit olish
                  </a>
                </div>
                <button
                  className="btn !px-2.5 !py-1 text-[11px]"
                  onClick={() => test(provider.name)}
                  disabled={busy === `test:${provider.name}` || saved.length < provider.keys.length}
                  title={
                    saved.length < provider.keys.length
                      ? "Avval barcha maydonlarni kiriting"
                      : "Kalitni tekshirish (bepul so'rov)"
                  }
                >
                  <Icon name="refresh" size={12} />
                  {busy === `test:${provider.name}` ? "Tekshirish..." : "Tekshirish"}
                </button>
              </div>

              <div className="mt-3 space-y-3">
                {provider.keys.map((key) => {
                  const existing = saved.find((item) => item.key_name === key.name);
                  return (
                    <div key={key.name}>
                      <div className="flex items-center justify-between gap-2">
                        <label className="text-[11px] font-medium text-slate-400">{key.label}</label>
                        {existing && (
                          <span className="mono text-[10px] text-slate-500" title={existing.note || undefined}>
                            {existing.masked_value}
                          </span>
                        )}
                      </div>
                      <div className="mt-1 flex gap-1.5">
                        <input
                          className="input min-w-0 flex-1 text-xs"
                          type="password"
                          autoComplete="off"
                          placeholder={existing ? "Yangi qiymat (ixtiyoriy)" : key.placeholder}
                          value={valueFor(provider.name, key.name)}
                          onChange={(event) => setValue(provider.name, key.name, event.target.value)}
                        />
                        <button
                          className="btn !px-3 !py-1.5 text-xs"
                          onClick={() => save(provider.name, key.name)}
                          disabled={busy === `${provider.name}:${key.name}` || valueFor(provider.name, key.name).trim().length < 8}
                        >
                          {busy === `${provider.name}:${key.name}` ? "..." : "Saqlash"}
                        </button>
                        {existing && (
                          <button
                            className="btn btn-ghost !px-2 !py-1.5 text-xs"
                            onClick={() => remove(existing)}
                            disabled={busy === existing.id}
                            title="Kalitni o'chirish"
                          >
                            <Icon name="x" size={13} />
                          </button>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>

              {provider.name !== "cloudflare" && isSaved(provider.name, "api_key") && (
                <p className="mt-2 text-[10px] text-slate-600">
                  Saqlangan: {formatDate(saved[0]?.updated_at)} · {saved[0]?.note || "izoh yo'q"}
                </p>
              )}
              {isSaved(provider.name, "api_key") && modelIds.length > 1 && (
                <div className="mt-2">
                  <label className="text-[10px] font-medium text-slate-400">Asosiy model</label>
                  <select
                    className="input mt-1 text-[11px]"
                    value={primaryModel}
                    onChange={(event) => changePrimaryModel(provider.name, event.target.value)}
                    disabled={busy === `primary:${provider.name}`}
                  >
                    {modelIds.map((modelId) => (
                      <option key={modelId} value={modelId}>
                        {modelId}
                      </option>
                    ))}
                  </select>
                </div>
              )}
              <input
                className="input mt-2 text-[11px]"
                placeholder="Izoh (ixtiyoriy, kalitsiz)"
                value={noteFor(provider.name)}
                onChange={(event) => setNote(provider.name, event.target.value)}
                maxLength={200}
              />
              <p className="mt-2 text-[10px] leading-relaxed text-slate-600">
                Kalit faqat serverda shifrlangan holda saqlanadi. U boshqa foydalanuvchiga ko'rinmaydi va
                audit jurnaliga qiymat yozilmaydi. <a className="text-accent hover:underline" href={provider.docs} target="_blank" rel="noreferrer">Hujjatlar</a>
              </p>
            </section>
          );
        })}
      </div>

      <p className="text-[11px] leading-relaxed text-slate-500">
        Kalit qo'shish pullik xizmatni avtomatik yoqmaydi. Tizim faqat tasdiqlangan bepul tarif
        identifikatorlariga ruxsat beradi; moliyaviy siyosat server tomonida qat'iy nazorat qilinadi.
      </p>
    </div>
  );
}