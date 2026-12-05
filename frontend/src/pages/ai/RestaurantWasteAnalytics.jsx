import { useEffect, useState } from "react";
import Navbar from "../../components/Navbar";
import { DateRangeFilters } from "../../components/ai/States";
import { EmptyState, ErrorState, LoadingState, SectionHeading, StatCard } from "../../components/ai/States";
import { LineChart } from "../../components/analytics/Charts";
import { getMyRestaurantProfile, getRestaurantWasteSummary, getRestaurantWasteTrends } from "../../services/api";
import { formatMoney, formatQuantity, formatRatioPercent } from "../../utils/formatters";

const label = (key) => key.replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
const display = (key, value) => key.includes("rate") ? formatRatioPercent(value) : key.includes("value") ? formatMoney(value) : formatQuantity(value);

function RestaurantWasteAnalytics() {
  const [profileRequest, setProfileRequest] = useState(null);
  const [filters, setFilters] = useState({ start_date: "", end_date: "", group_by: "monthly" });
  const [retry, setRetry] = useState(0);
  const profileKey = String(retry);
  const requestKey = JSON.stringify([profileRequest?.restaurant?.restaurant_id, filters, retry]);
  const [analyticsRequest, setAnalyticsRequest] = useState(null);
  useEffect(() => {
    const controller = new AbortController();
    getMyRestaurantProfile(controller.signal).then((restaurant) => {
      if (!controller.signal.aborted) setProfileRequest({ key: profileKey, restaurant });
    }).catch((error) => {
      if (!controller.signal.aborted && error.name !== "AbortError") setProfileRequest({ key: profileKey, error });
    });
    return () => controller.abort();
  }, [profileKey]);
  const profile = profileRequest?.key === profileKey ? profileRequest : null;
  const restaurant = profile?.restaurant || null;
  const requestRestaurantId = restaurant?.restaurant_id;
  useEffect(() => {
    if (!requestRestaurantId) return undefined;
    const controller = new AbortController();
    Promise.all([getRestaurantWasteSummary(requestRestaurantId, filters, controller.signal), getRestaurantWasteTrends(requestRestaurantId, filters, controller.signal)])
      .then(([summary, trends]) => {
        if (!controller.signal.aborted) setAnalyticsRequest({ key: requestKey, summary, trends });
      })
      .catch((error) => {
        if (!controller.signal.aborted && error.name !== "AbortError") setAnalyticsRequest({ key: requestKey, error });
      });
    return () => controller.abort();
  }, [requestRestaurantId, filters, retry, requestKey]);
  const currentRequest = analyticsRequest?.key === requestKey ? analyticsRequest : null;
  const summary = currentRequest?.summary;
  const trends = currentRequest?.trends;
  const error = profile?.error || currentRequest?.error;
  const loading = (!profile && !error) || Boolean(restaurant && !currentRequest);
  const metrics = summary?.metrics || {};
  const quality = summary?.data_quality || {};
  const displayMetrics = Object.entries(metrics).filter(([, value]) => value === null || ["string", "number", "boolean"].includes(typeof value));
  const chartData = (trends?.trends || []).map((row) => ({ period: row.period_start, supplied: row.supplied_quantity_units, collected: row.collected_quantity_units_current_status }));
  return <div className="min-h-screen bg-orange-50"><Navbar /><main className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
    <SectionHeading eyebrow="Restaurant partner · operational records" title="Food rescue and waste analytics" />
    <p className="mb-5 text-sm text-slate-600">Potentially expired stock is an indicator only, not confirmed disposal. Completed booking value is recorded transaction value, not verified revenue. Food rescue rate is a ratio from documented supply and completed quantities.</p>
    {restaurant && <p className="mb-4 text-sm text-slate-600">{restaurant.restaurant_name} · Restaurant #{restaurant.restaurant_id}</p>}
    <DateRangeFilters value={filters} onChange={setFilters} grouping />
    {loading && <div className="mt-5"><LoadingState label="Loading restaurant analytics…" /></div>}
    {error && <div className="mt-5"><ErrorState error={error} onRetry={() => setRetry((value) => value + 1)} /></div>}
    {!loading && summary && <>
      {quality && Object.values(quality).some((value) => value === false || (typeof value === "number" && value > 0)) && <div role="status" className="my-5 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">Data quality notes are present. Incomplete supply may make the rescue rate unavailable. Review the backend quality flags below.</div>}
      <section className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">{displayMetrics.map(([key, value]) => <StatCard key={key} label={label(key)} value={value === null ? "Unavailable" : display(key, value)} note={key === "food_rescue_rate" && metrics.food_rescue_rate_status ? label(metrics.food_rescue_rate_status) : undefined} />)}</section>
      <section className="mt-6"><LineChart title="Documented supply and collected quantity" data={chartData} series={[{ key: "supplied", label: "Documented supply (units)" }, { key: "collected", label: "Completed quantities (units)" }]} /></section>
      <section className="mt-6 grid gap-4 lg:grid-cols-2"><div className="rounded-2xl bg-white p-5 shadow-sm"><h2 className="font-semibold">Data quality</h2><dl className="mt-3 space-y-2 text-sm">{Object.entries(quality).filter(([, value]) => ["string", "number", "boolean"].includes(typeof value)).map(([key, value]) => <div key={key} className="flex justify-between gap-3 border-b border-slate-100 py-2"><dt className="text-slate-600">{label(key)}</dt><dd className="text-right font-medium text-slate-900">{typeof value === "boolean" ? (value ? "Yes" : "No") : String(value)}</dd></div>)}</dl></div>
        <div className="rounded-2xl bg-white p-5 shadow-sm"><h2 className="font-semibold">Period and definition</h2><p className="mt-3 text-sm text-slate-600">{summary.period?.start_date} to {summary.period?.end_date} · {summary.period?.timezone || "Asia/Kolkata"}</p><p className="mt-2 text-sm text-slate-600">{trends?.cohort_note || "Metrics follow the backend's inventory movement and booking cohort definitions."}</p></div></section>
      {chartData.length === 0 && <div className="mt-5"><EmptyState title="No trend observations">No missing historical periods are filled with zero.</EmptyState></div>}
    </>}
  </main></div>;
}

export default RestaurantWasteAnalytics;
