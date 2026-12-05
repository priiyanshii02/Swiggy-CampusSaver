import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import Navbar from "../../components/Navbar";
import { EmptyState, ErrorState, LoadingState, SectionHeading } from "../../components/ai/States";
import { formatDateOnly, formatMoney } from "../../utils/formatters";
import { recommendationScoreLabel } from "../../utils/aiPresentation";
import { getStudentRecommendations } from "../../services/api";

const initial = { campus_location: "", category: "", min_price: "", max_price: "", pickup_date: "", restaurant_id: "", limit: 10, offset: 0 };

function StudentRecommendations({ embedded = false }) {
  const [filters, setFilters] = useState(initial);
  const [retry, setRetry] = useState(0);
  const [imageErrors, setImageErrors] = useState({});
  const requestKey = `${JSON.stringify(filters)}:${retry}`;
  const [request, setRequest] = useState(null);

  useEffect(() => {
    const controller = new AbortController();
    getStudentRecommendations(filters, controller.signal).then((result) => {
      if (!controller.signal.aborted) setRequest({ key: requestKey, result });
    }).catch((error) => {
      if (!controller.signal.aborted && error.name !== "AbortError") setRequest({ key: requestKey, error });
    });
    return () => controller.abort();
  }, [filters, retry, requestKey]);

  const currentRequest = request?.key === requestKey ? request : null;
  const result = currentRequest?.result;
  const error = currentRequest?.error;
  const loading = currentRequest === null;

  const set = (key, value) => setFilters((current) => ({ ...current, [key]: value, offset: 0 }));
  const content = <section className={embedded ? "mt-10" : "mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8"}>
    <SectionHeading eyebrow="Student discovery" title="Recommended for you">
      {!embedded && <Link to="/student-discovery" className="rounded-lg border border-orange-200 px-4 py-2 text-sm font-semibold text-orange-700">Explore all meals</Link>}
    </SectionHeading>
    {result?.strategy === "cold_start" && <aside className="mb-4 rounded-xl border border-sky-200 bg-sky-50 p-4 text-sm text-sky-900"><b>Getting to know your taste</b><p className="mt-1">These suggestions use currently available listing details. Personalization improves as completed booking history becomes available.</p></aside>}
    {result?.strategy === "personalized" && <p className="mb-4 text-sm text-slate-600">Ranked suggestions use your completed booking history and current listing information. Scores are ranking scores, not probabilities or accuracy.</p>}
    <div className="mb-5 grid gap-3 rounded-2xl bg-white p-4 shadow-sm sm:grid-cols-2 lg:grid-cols-4">
      <label className="grid gap-1 text-xs font-semibold text-slate-600">Campus location<input value={filters.campus_location} onChange={(e) => set("campus_location", e.target.value)} className="rounded-lg border p-2 text-sm" /></label>
      <label className="grid gap-1 text-xs font-semibold text-slate-600">Category<select value={filters.category} onChange={(e) => set("category", e.target.value)} className="rounded-lg border p-2 text-sm"><option value="">All categories</option>{["meals", "snacks", "bakery", "beverages", "desserts", "produce", "other"].map((x) => <option key={x}>{x}</option>)}</select></label>
      <label className="grid gap-1 text-xs font-semibold text-slate-600">Minimum price<input type="number" min="0" value={filters.min_price} onChange={(e) => set("min_price", e.target.value)} className="rounded-lg border p-2 text-sm" /></label>
      <label className="grid gap-1 text-xs font-semibold text-slate-600">Maximum price<input type="number" min="0" value={filters.max_price} onChange={(e) => set("max_price", e.target.value)} className="rounded-lg border p-2 text-sm" /></label>
      <label className="grid gap-1 text-xs font-semibold text-slate-600">Pickup date<input type="date" value={filters.pickup_date} onChange={(e) => set("pickup_date", e.target.value)} className="rounded-lg border p-2 text-sm" /></label>
      <label className="grid gap-1 text-xs font-semibold text-slate-600">Restaurant ID<input type="number" min="1" value={filters.restaurant_id} onChange={(e) => set("restaurant_id", e.target.value)} className="rounded-lg border p-2 text-sm" /></label>
    </div>
    {loading && <LoadingState label="Finding available meals…" />}
    {error && <ErrorState error={error} onRetry={() => setRetry((n) => n + 1)} />}
    {!loading && !error && result?.recommendations?.length === 0 && <EmptyState title="No recommendations match these filters">Try a wider budget, pickup date, or campus location.</EmptyState>}
    {!!result?.recommendations?.length && <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">{result.recommendations.map((item) => <article key={item.listing_id} className="overflow-hidden rounded-2xl bg-white shadow-sm ring-1 ring-slate-100">
      {item.image_url && !imageErrors[item.listing_id] ? <img src={item.image_url} alt={item.food_name} onError={() => setImageErrors((prev) => ({ ...prev, [item.listing_id]: true }))} className="h-40 w-full object-cover" /> : <div className="flex h-24 items-center justify-center bg-orange-50 text-sm text-orange-800">CampusSaver meal</div>}
        <div className="space-y-3 p-5"><div className="flex items-start justify-between gap-3"><div><h3 className="font-bold text-slate-900">{item.food_name}</h3><p className="text-sm text-slate-600">{item.restaurant_name} · {item.campus_location}</p></div><span className="rounded-full bg-orange-100 px-2.5 py-1 text-xs font-bold text-orange-800">{recommendationScoreLabel(item.recommendation_score)}</span></div>
        <div className="flex flex-wrap items-center gap-2"><b className="text-lg text-orange-700">{formatMoney(item.discounted_price)}</b><span className="text-sm text-slate-400 line-through">{formatMoney(item.regular_price)}</span><span className="text-xs font-semibold text-emerald-700">{Number(item.discount_percentage).toFixed(0)}% off</span></div>
        <p className="text-sm capitalize text-slate-600">{item.category} · {item.available_quantity} available</p><p className="text-sm text-slate-600">Pickup {formatDateOnly(item.pickup_date)} · {String(item.pickup_start_time).slice(0, 5)}–{String(item.pickup_end_time).slice(0, 5)}</p>
        <ul className="list-inside list-disc text-xs text-slate-600">{item.recommendation_reasons.map((reason, i) => <li key={`${reason}-${i}`}>{reason}</li>)}</ul>
        <Link to={`/student-listings/${item.listing_id}`} className="inline-flex w-full justify-center rounded-lg bg-orange-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-orange-700">View and book</Link>
      </div></article>)}</div>}
    {!loading && result && <div className="mt-5 flex items-center justify-between"><span className="text-sm text-slate-600">{result.total_ranked} ranked · {result.returned} shown</span><div className="flex gap-2"><button type="button" disabled={filters.offset <= 0 || loading} onClick={() => setFilters((current) => ({ ...current, offset: Math.max(0, current.offset - current.limit) }))} className="rounded-lg border px-3 py-2 text-sm disabled:opacity-40">Previous</button><button type="button" disabled={filters.offset + filters.limit >= result.total_ranked || loading} onClick={() => setFilters((current) => ({ ...current, offset: current.offset + current.limit }))} className="rounded-lg border px-3 py-2 text-sm disabled:opacity-40">Next</button></div></div>}
  </section>;
  return embedded ? content : <div className="min-h-screen bg-orange-50"><Navbar />{content}</div>;
}

export default StudentRecommendations;
