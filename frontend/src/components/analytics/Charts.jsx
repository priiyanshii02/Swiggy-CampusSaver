import { EmptyState } from "../ai/States";
import { chartSeriesSegments, hasChartValue } from "../../utils/aiPresentation";

const palette = ["#ea580c", "#0f766e", "#7c3aed", "#2563eb", "#ca8a04", "#dc2626"];

export function LineChart({ data, series, title }) {
  const rows = Array.isArray(data) ? data : [];
  const valid = rows;
  if (!valid.some((row) => series.some(({ key }) => hasChartValue(row[key])))) return <EmptyState title={`No ${title?.toLowerCase() || "chart"} data`}>The selected period contains no recorded points.</EmptyState>;
  const width = 720, height = 260, pad = 35;
  const vals = valid.flatMap((row) => series.map(({ key }) => hasChartValue(row[key]) ? Number(row[key]) : null).filter((v) => v !== null));
  const min = Math.min(0, ...vals), max = Math.max(1, ...vals), span = max - min || 1;
  const x = (i) => pad + i * (width - pad * 2) / Math.max(1, valid.length - 1);
  const y = (value) => height - pad - (value - min) * (height - pad * 2) / span;
  return <div className="rounded-2xl bg-white p-5 shadow-sm"><h3 className="mb-4 font-semibold text-slate-900">{title}</h3><div className="overflow-x-auto"><svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label={title} className="min-w-[560px] w-full"><line x1={pad} y1={height - pad} x2={width - pad} y2={height - pad} stroke="#cbd5e1" />{series.map((item, index) => {
    const segments = chartSeriesSegments(valid, item.key, x, y);
    return <g key={item.key}>{segments.map((points, segment) => <polyline key={`${item.key}-${segment}`} points={points} fill="none" stroke={palette[index % palette.length]} strokeWidth="3" strokeLinejoin="round" strokeLinecap="round" />)}<text x={width - pad - 5} y={22 + index * 16} textAnchor="end" fill={palette[index % palette.length]} fontSize="12">{item.label}</text></g>;
  })}{valid.map((row, i) => <text key={`${row.period || i}`} x={x(i)} y={height - 8} textAnchor="middle" fill="#64748b" fontSize="10">{String(row.period || row.date || "").slice(0, 10)}</text>)}</svg></div><div className="mt-2 flex flex-wrap gap-4 text-xs">{series.map((item, index) => <span key={item.key} className="inline-flex items-center gap-2"><i className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: palette[index % palette.length] }} />{item.label}</span>)}</div></div>;
}

export function BarChart({ data, labelKey = "label", valueKey = "value", title }) {
  const rows = (Array.isArray(data) ? data : []).filter((row) => hasChartValue(row[valueKey]));
  if (!rows.length) return <EmptyState title={`No ${title?.toLowerCase() || "chart"} data`}>There are no recorded values to chart.</EmptyState>;
  const max = Math.max(1, ...rows.map((row) => Number(row[valueKey])));
  return <div className="rounded-2xl bg-white p-5 shadow-sm"><h3 className="mb-4 font-semibold text-slate-900">{title}</h3><div className="space-y-3">{rows.map((row, index) => <div key={`${row[labelKey]}-${index}`}><div className="mb-1 flex justify-between gap-3 text-xs"><span className="truncate text-slate-600">{row[labelKey]}</span><b className="text-slate-900">{Number(row[valueKey]).toLocaleString()}</b></div><div className="h-2 overflow-hidden rounded-full bg-orange-50"><div className="h-full rounded-full bg-orange-500" style={{ width: `${Math.max(0, Number(row[valueKey]) / max * 100)}%` }} /></div></div>)}</div></div>;
}
