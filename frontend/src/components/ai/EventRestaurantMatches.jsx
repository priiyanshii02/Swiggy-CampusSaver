import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { EmptyState, ErrorState, LoadingState, SectionHeading } from "./States";
import { getEventRestaurantMatches } from "../../services/api";

const value = (item) => item === null || item === undefined ? "Evidence unavailable" : item;

export default function EventRestaurantMatches({ event }) {
  const [offset, setOffset] = useState(0);
  const [retry, setRetry] = useState(0);
  const requestKey = `${event.id}:${event.status}:${offset}:${retry}`;
  const [request, setRequest] = useState(null);
  useEffect(() => {
    if (!["open", "confirmed"].includes(event.status)) return undefined;
    const controller = new AbortController();
    getEventRestaurantMatches(event.id, { limit: 10, offset }, controller.signal).then((data) => {
      if (!controller.signal.aborted) setRequest({ key: requestKey, data });
    }).catch((error) => {
      if (!controller.signal.aborted && error.name !== "AbortError") setRequest({ key: requestKey, error });
    });
    return () => controller.abort();
  }, [event.id, event.status, offset, retry, requestKey]);
  if (!["open", "confirmed"].includes(event.status)) return null;
  const currentRequest = request?.key === requestKey ? request : null;
  const data = currentRequest?.data;
  const error = currentRequest?.error;
  const loading = currentRequest === null;
  return <section className="mt-8">
    <SectionHeading eyebrow="Advisory ranking" title="AI restaurant matching"><Link to={`/events/${event.id}/quotations`} className="rounded-lg border border-orange-200 px-4 py-2 text-sm font-semibold text-orange-700">Open quotation workflow</Link></SectionHeading>
    <p className="mb-4 text-sm text-slate-600">Compatibility evidence is not a guaranteed offer. Text similarity does not verify dietary or allergen safety; missing capacity or pricing remains unavailable.</p>
    {loading && <LoadingState label="Comparing eligible restaurants…" />}
    {error && <ErrorState error={error} onRetry={() => setRetry((n) => n + 1)} />}
    {!loading && data?.matches?.length === 0 && <EmptyState title="No eligible restaurant matches">You can still use the existing restaurant directory and quotation request flow.</EmptyState>}
    {data?.matches?.length > 0 && <div className="space-y-3">{data.matches.map((match) => <article key={match.restaurant_id} className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-100"><div className="flex flex-wrap items-start justify-between gap-3"><div><h3 className="text-lg font-bold text-slate-900">{match.restaurant_name}</h3><p className="text-sm text-slate-600">{match.campus_location || "Campus location unavailable"}</p></div><div className="text-right"><p className="text-xl font-bold text-orange-700">{match.matching_score == null ? "Unscored" : `${Number(match.matching_score).toFixed(1)} / 100`}</p><p className="text-xs text-slate-500">Evidence coverage {Math.round(match.evidence_coverage * 100)}%</p></div></div>
        <dl className="mt-4 grid gap-3 text-sm sm:grid-cols-2 lg:grid-cols-4">{[["Food requirement similarity", match.component_scores?.food_compatibility], ["Budget evidence", match.budget_compatibility_status], ["Capacity evidence", match.capacity_evidence_status === "unknown" ? null : match.capacity_evidence_note], ["Completed-order evidence", match.historical_performance?.completed_order_count == null ? null : `${match.historical_performance.completed_order_count} completed orders`]].map(([name, metric]) => <div key={name} className="rounded-xl bg-slate-50 p-3"><dt className="text-xs text-slate-500">{name}</dt><dd className="mt-1 font-semibold capitalize text-slate-800">{value(typeof metric === "number" ? `${Math.round(metric * 100)}%` : metric)}</dd></div>)}</dl>
        {!match.food_safety_or_dietary_capability_verified && <p className="mt-3 rounded-lg bg-amber-50 p-3 text-xs text-amber-900">Dietary or allergen compatibility has not been verified.</p>}
        {!!match.missing_evidence?.length && <p className="mt-3 text-xs text-slate-500">Missing evidence: {match.missing_evidence.join(", ")}</p>}
        <ul className="mt-3 list-inside list-disc text-sm text-slate-600">{match.matching_reasons.map((reason, index) => <li key={`${reason}-${index}`}>{reason}</li>)}</ul>
      </article>)}</div>}
    {data && <div className="mt-4 flex justify-between text-sm"><span>{data.returned} of {data.total_ranked_candidates} ranked matches · {data.event_name}</span><div className="flex gap-2"><button type="button" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - data.limit))} className="rounded-lg border px-3 py-2 disabled:opacity-40">Previous</button><button type="button" disabled={offset + data.returned >= data.total_ranked_candidates} onClick={() => setOffset(offset + data.limit)} className="rounded-lg border px-3 py-2 disabled:opacity-40">Next</button></div></div>}
  </section>;
}
