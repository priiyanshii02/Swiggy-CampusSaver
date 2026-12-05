import { datasetSourceLabel } from "../../utils/aiPresentation";

export function LoadingState({ label = "Loading data…" }) {
  return <div role="status" className="animate-pulse rounded-2xl bg-white p-6 text-sm text-slate-500 shadow-sm">{label}</div>;
}

export function EmptyState({ title = "No data available", children }) {
  return <div className="rounded-2xl border border-dashed border-orange-200 bg-white p-8 text-center"><h3 className="font-semibold text-slate-900">{title}</h3>{children && <p className="mt-2 text-sm text-slate-600">{children}</p>}</div>;
}

export function ErrorState({ error, onRetry }) {
  const unavailable = [404, 409, 503].includes(error?.status);
  return <div role="alert" className={`rounded-xl border p-4 text-sm ${unavailable ? "border-amber-200 bg-amber-50 text-amber-900" : "border-red-200 bg-red-50 text-red-800"}`}>
    <p className="font-semibold">{error?.status === 409 ? "More history is needed" : error?.status === 503 ? "Model unavailable" : error?.status === 403 ? "Access denied" : error?.status === 404 ? "Record unavailable" : error?.kind === "network" ? "Connection problem" : "Could not load this section"}</p>
    <p className="mt-1">{error?.message || "Please try again."}</p>
    {onRetry && <button type="button" onClick={onRetry} className="mt-3 rounded-lg border border-current px-3 py-1.5 font-semibold">Try again</button>}
  </div>;
}

export function SourceBadge({ source, demonstrationOnly }) {
  const demo = source === "synthetic" || demonstrationOnly === true;
  return <span className={`inline-flex rounded-full px-3 py-1 text-xs font-bold ${demo ? "bg-violet-100 text-violet-800" : "bg-emerald-100 text-emerald-800"}`}>
    {datasetSourceLabel(source, demonstrationOnly)}
  </span>;
}

export function StatCard({ label, value, note }) {
  return <article className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-100"><p className="text-sm text-slate-500">{label}</p><p className="mt-2 break-words text-2xl font-bold text-slate-900">{value ?? "Unavailable"}</p>{note && <p className="mt-1 text-xs text-slate-500">{note}</p>}</article>;
}

export function SectionHeading({ eyebrow, title, children }) {
  return <div className="mb-5 flex flex-wrap items-end justify-between gap-3"><div>{eyebrow && <p className="text-xs font-bold uppercase tracking-wider text-orange-700">{eyebrow}</p>}<h2 className="mt-1 text-2xl font-bold text-slate-900">{title}</h2></div>{children}</div>;
}

export function DateRangeFilters({ value, onChange, grouping = false }) {
  const update = (key, next) => onChange({ ...value, [key]: next });
  return <div className="flex flex-wrap items-end gap-3 rounded-2xl bg-white p-4 shadow-sm">
    <label className="grid gap-1 text-xs font-semibold text-slate-600">Start date<input type="date" value={value.start_date || ""} onChange={(e) => update("start_date", e.target.value)} className="rounded-lg border border-slate-300 px-3 py-2 text-sm" /></label>
    <label className="grid gap-1 text-xs font-semibold text-slate-600">End date<input type="date" value={value.end_date || ""} onChange={(e) => update("end_date", e.target.value)} className="rounded-lg border border-slate-300 px-3 py-2 text-sm" /></label>
    {grouping && <label className="grid gap-1 text-xs font-semibold text-slate-600">Grouping<select value={value.group_by || "daily"} onChange={(e) => update("group_by", e.target.value)} className="rounded-lg border border-slate-300 px-3 py-2 text-sm"><option value="daily">Daily</option><option value="weekly">Weekly</option><option value="monthly">Monthly</option></select></label>}
  </div>;
}
