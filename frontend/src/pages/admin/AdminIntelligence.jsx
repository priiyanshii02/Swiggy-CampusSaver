import { useEffect, useState } from "react";
import Navbar from "../../components/Navbar";
import { DateRangeFilters, EmptyState, ErrorState, LoadingState, SectionHeading, SourceBadge, StatCard } from "../../components/ai/States";
import { BarChart, LineChart } from "../../components/analytics/Charts";
import { getAdminAnalyticsEvents, getAdminAnalyticsModels, getAdminAnalyticsOverview, getAdminAnalyticsRestaurants, getAdminAnalyticsTrends } from "../../services/api";
import { formatMoney, formatRatioPercent } from "../../utils/formatters";

const tabs = ["Overview", "Trends", "Restaurants", "Events", "AI models"];
const pretty = (key) => key.replaceAll("_", " ").replace(/\b\w/g, (character) => character.toUpperCase());
const number = (value) => typeof value === "number" && Number.isFinite(value);
const findStatusDistribution = (object) => Object.entries(object || {}).find(([key, value]) => key.includes("distribution") && value && typeof value === "object" && !Array.isArray(value))?.[1] || {};

function AdminIntelligence() {
  const [tab, setTab] = useState("Overview");
  const [filters, setFilters] = useState({ start_date: "", end_date: "", group_by: "daily" });
  const [offset, setOffset] = useState(0);
  const [retry, setRetry] = useState(0);
  const requestKey = JSON.stringify([filters, offset, retry]);
  const [analyticsRequest, setAnalyticsRequest] = useState(null);
  useEffect(() => {
    const controller = new AbortController();
    Promise.all([
      getAdminAnalyticsOverview(filters, controller.signal),
      getAdminAnalyticsTrends(filters, controller.signal),
      getAdminAnalyticsRestaurants({ ...filters, limit: 20, offset }, controller.signal),
      getAdminAnalyticsEvents(filters, controller.signal),
      getAdminAnalyticsModels(controller.signal),
    ]).then(([overview, trends, restaurants, events, modelData]) => {
      if (!controller.signal.aborted) setAnalyticsRequest({ key: requestKey, overview, trends, restaurants, events, modelData });
    }).catch((error) => {
      if (!controller.signal.aborted && error.name !== "AbortError") setAnalyticsRequest({ key: requestKey, error });
    });
    return () => controller.abort();
  }, [filters, offset, retry, requestKey]);
  const currentRequest = analyticsRequest?.key === requestKey ? analyticsRequest : null;
  const { overview, trends, restaurants, events, modelData } = currentRequest || {};
  const error = currentRequest?.error;
  const loading = currentRequest === null;

  const totals = overview?.current_platform_totals || {};
  const userTotals = totals.users || {};
  const roleTotals = userTotals.current_users_by_role || {};
  const bookings = totals.bookings || {};
  const bookingStatuses = bookings.current_status_distribution || {};
  const bookingCounts = Object.entries(bookingStatuses).map(([label, value]) => ({ label, value }));
  const listingStatuses = findStatusDistribution(totals.food_listings);
  const restaurantStatuses = totals.restaurants?.current_approval_status_distribution || {};
  const rescueRate = overview?.food_rescue_analytics?.food_rescue_rate;
  const recentTrends = (trends?.trends || []).map((row) => ({
    period: row.period_start,
    users: row.user_registrations ?? null,
    listings: row.listing_creation ?? null,
    bookings: row.booking_creation ?? null,
    events: row.event_creation ?? null,
  }));
  const rescueTrends = (trends?.trends || []).map((row) => ({
    period: row.period_start,
    documented: row.food_rescue_pickup_date_cohort?.documented_supply_units ?? null,
    collected: row.food_rescue_pickup_date_cohort?.collected_quantity_units_current_status ?? null,
  }));
  const valueTrends = (trends?.trends || []).map((row) => ({
    period: row.period_start,
    completed_value: row.booking_completed_value_current_status?.completed_value == null
      ? null : Number(row.booking_completed_value_current_status.completed_value),
  }));

  const renderKeyValues = (data, excluded = []) => {
    if (!data || typeof data !== "object") return <span className="text-slate-500">Unavailable</span>;
    const entries = Object.entries(data).filter(([key]) => !excluded.includes(key));
    if (!entries.length) return <p className="text-sm text-slate-500">No records available.</p>;
    return <div className="grid gap-3 sm:grid-cols-2">{entries.map(([key, value]) => <div key={key} className="rounded-xl bg-slate-50 p-3"><p className="text-xs font-semibold capitalize text-slate-500">{pretty(key)}</p>{value && typeof value === "object" ? <dl className="mt-2 space-y-1 text-sm">{Object.entries(value).filter(([, child]) => child === null || ["string", "number", "boolean"].includes(typeof child)).map(([childKey, child]) => <div key={childKey} className="flex justify-between gap-2"><dt className="capitalize text-slate-600">{pretty(childKey)}</dt><dd className="text-right font-semibold text-slate-800">{child === null ? "Unavailable" : String(child)}</dd></div>)}</dl> : <p className="mt-1 text-xl font-bold text-slate-900">{value === null ? "Unavailable" : number(value) ? value.toLocaleString() : String(value)}</p>}</div>)}</div>;
  };

  const renderModels = () => {
    if (!modelData?.models?.length) return <EmptyState title="No model monitoring records">The monitoring endpoint returned no model cards.</EmptyState>;
    return <div className="grid gap-4 xl:grid-cols-2">{modelData.models.map((model, index) => {
      const metrics = model.selected_metrics || {};
      const source = model.dataset_source;
      return <article key={`${model.model_name}-${source}-${index}`} className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-100"><div className="flex flex-wrap items-start justify-between gap-3"><div><h3 className="text-lg font-bold text-slate-900">{pretty(model.model_name || "Algorithm")}</h3><p className="capitalize text-sm text-slate-600">{pretty(model.model_type || "Unavailable")} · {model.model_version || "No version"}</p></div><SourceBadge source={source} demonstrationOnly={model.demonstration_only} /></div>
        <p className="mt-3 text-sm text-slate-700">Availability: <b>{pretty(model.availability_status || "unknown")}</b> · Artifact: {model.artifact_available ? "present" : "missing"} · Integrity checked: {model.artifact_integrity_checked ? "yes" : "no"}</p>
        {model.demonstration_only && <p className="mt-2 rounded-lg bg-violet-50 p-3 text-xs text-violet-900">Demonstration-only evaluation. These metrics are not real-world accuracy.</p>}
        <div className="mt-4 grid gap-2 sm:grid-cols-2">{[["Training time", model.training_timestamp], ["Training dates", model.training_date_range ? `${model.training_date_range.start} – ${model.training_date_range.end}` : null], ["Evaluation dates", model.evaluation_date_range ? `${model.evaluation_date_range.start} – ${model.evaluation_date_range.end}` : null], ["Training samples", model.training_sample_count], ["Testing samples", model.evaluation_sample_count], ["MAE", metrics.mae], ["RMSE", metrics.rmse], ["R-squared", metrics.r2]].map(([label, value]) => <div key={label} className="rounded-lg bg-slate-50 p-3"><p className="text-xs text-slate-500">{label}</p><p className="mt-1 break-words text-sm font-semibold text-slate-900">{value === null || value === undefined ? "Unavailable" : typeof value === "number" ? value.toLocaleString(undefined, { maximumFractionDigits: 4 }) : String(value)}</p></div>)}</div>
        <div className="mt-3 rounded-lg border border-slate-100 p-3"><p className="text-xs font-semibold text-slate-600">Historical mean baseline</p><p className="text-sm">MAE {model.baseline_metrics?.mae ?? "Unavailable"} · RMSE {model.baseline_metrics?.rmse ?? "Unavailable"} · R² {model.baseline_metrics?.r2 ?? "Unavailable"}</p></div><p className="mt-3 text-xs text-slate-500">{model.evaluation_scope || model.limitations?.join(" ") || "Evaluation details unavailable."}</p></article>;
    })}</div>;
  };

  return <div className="min-h-screen bg-orange-50"><Navbar /><main className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
    <SectionHeading eyebrow="Administrator · read-only operational analytics" title="Admin intelligence" />
    <p className="mb-5 text-sm text-slate-600">Current totals describe current state. Date filters describe creation cohorts. Completed values are stored transaction values, not verified revenue.</p>
    <DateRangeFilters value={filters} onChange={(next) => { setOffset(0); setFilters(next); }} grouping />
    <div role="tablist" aria-label="Analytics sections" className="my-5 flex flex-wrap gap-2">{tabs.map((name) => <button role="tab" aria-selected={tab === name} key={name} type="button" onClick={() => setTab(name)} className={`rounded-full px-4 py-2 text-sm font-semibold ${tab === name ? "bg-orange-600 text-white" : "bg-white text-slate-700 ring-1 ring-slate-200"}`}>{name}</button>)}</div>
    {loading && <LoadingState label="Loading admin analytics…" />}{error && <ErrorState error={error} onRetry={() => setRetry((n) => n + 1)} />}
    {!loading && !error && <>
      {tab === "Overview" && <><section className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4"><StatCard label="Registered users" value={userTotals.current_registered_users ?? 0} note="Registered, not active users" />{Object.entries(roleTotals).map(([role, count]) => <StatCard key={role} label={pretty(role)} value={count} />)}<StatCard label="Approved restaurants" value={totals.restaurants?.approved_profiles ?? 0} /><StatCard label="Food listings" value={totals.food_listings?.current_total_listings ?? 0} /><StatCard label="Bookings" value={bookings.current_total_booking_count ?? 0} /><StatCard label="Completed bookings" value={bookingStatuses.completed ?? 0} /><StatCard label="Campus events" value={totals.events?.current_total_event_count ?? 0} /><StatCard label="Food rescue rate" value={formatRatioPercent(rescueRate)} note={overview?.food_rescue_analytics?.food_rescue_rate_status || "Ratio from Module 7"} /><StatCard label="Completed student booking value" value={formatMoney(overview?.financial_analytics?.completed_student_booking_value)} note="Stored value; not verified revenue" /><StatCard label="Completed event order value" value={formatMoney(overview?.financial_analytics?.completed_event_order_value_in_created_cohort)} note="Stored value; not verified revenue" /></section><section className="mt-6 grid gap-4 lg:grid-cols-3"><BarChart title="User roles" data={Object.entries(roleTotals).map(([label, value]) => ({ label, value }))} /><BarChart title="Restaurant approval status" data={Object.entries(restaurantStatuses).map(([label, value]) => ({ label, value }))} /><BarChart title="Booking status" data={bookingCounts} /><BarChart title="Listing status" data={Object.entries(listingStatuses).map(([label, value]) => ({ label, value }))} /><div className="rounded-2xl bg-white p-5 text-sm text-slate-600 shadow-sm lg:col-span-2"><h3 className="mb-2 font-semibold text-slate-900">Metric definitions</h3>{renderKeyValues(overview?.metric_definitions)}<p className="mt-3">Expected attendees are not actual attendance. Account status does not indicate activity.</p></div></section></>}
      {tab === "Trends" && <><LineChart title={`Platform activity (${filters.group_by})`} data={recentTrends} series={[{ key: "users", label: "New users" }, { key: "listings", label: "Listings created" }, { key: "bookings", label: "Bookings" }, { key: "events", label: "Events" }]} /><div className="mt-4 grid gap-4 lg:grid-cols-2"><LineChart title="Pickup-date cohort rescue quantities" data={rescueTrends} series={[{ key: "documented", label: "Documented supply" }, { key: "collected", label: "Completed quantity" }]} /><LineChart title="Completed booking value by booking date" data={valueTrends} series={[{ key: "completed_value", label: "Stored completed value (INR)" }]} /></div><p className="mt-3 rounded-xl bg-white p-4 text-xs text-slate-600">{trends?.data_quality?.unknown_or_unobserved_period_values_are_null ? "Unobserved periods are null; no zero-filling is applied." : "Period coverage follows the API response."} Rescue counts follow pickup-date cohorts. Booking value follows booking creation date and current status, and is not verified revenue.</p><div className="mt-4 rounded-2xl bg-white p-5">{renderKeyValues(trends?.metric_time_bases)}</div></>}
      {tab === "Restaurants" && <><div className="overflow-x-auto rounded-2xl bg-white p-4 shadow-sm"><table className="w-full min-w-[760px] text-left text-sm"><thead><tr className="border-b text-xs uppercase text-slate-500">{["Restaurant", "Approval", "Listings", "Bookings", "Completed", "Collected units", "Rescue rate"].map((head) => <th key={head} className="p-3">{head}</th>)}</tr></thead><tbody>{(restaurants?.items || []).map((item) => <tr key={item.restaurant_id} className="border-b border-slate-100"><td className="p-3 font-semibold">{item.restaurant_name} · #{item.restaurant_id}</td><td className="p-3 capitalize">{item.current_approval_status}</td><td className="p-3">{item.current_listing_count}</td><td className="p-3">{item.booking_count_in_range}</td><td className="p-3">{item.completed_booking_count_in_range}</td><td className="p-3">{item.food_rescue?.collected_quantity_units ?? "Unavailable"}</td><td className="p-3">{formatRatioPercent(item.food_rescue?.food_rescue_rate)}</td></tr>)}</tbody></table>{!restaurants?.items?.length && <EmptyState title="No restaurant records">No values are fabricated when the database is empty.</EmptyState>}</div><div className="mt-4 flex justify-between text-sm"><span>{restaurants?.pagination?.total_records || 0} restaurants</span><div className="flex gap-2"><button type="button" disabled={offset <= 0} onClick={() => setOffset(Math.max(0, offset - 20))} className="rounded border px-3 py-2 disabled:opacity-40">Previous</button><button type="button" disabled={offset + 20 >= (restaurants?.pagination?.total_records || 0)} onClick={() => setOffset(offset + 20)} className="rounded border px-3 py-2 disabled:opacity-40">Next</button></div></div></>}
      {tab === "Events" && <div className="grid gap-4 lg:grid-cols-2">{Object.entries(events || {}).filter(([key]) => !["generated_at", "period", "data_quality", "restaurant_id_filter_applies_to"].includes(key)).map(([key, value]) => <article key={key} className="rounded-2xl bg-white p-5 shadow-sm"><h3 className="mb-3 text-lg font-semibold">{pretty(key)}</h3>{renderKeyValues(value)}</article>)}</div>}
      {tab === "AI models" && <><p className="mb-4 rounded-xl bg-amber-50 p-4 text-sm text-amber-900">Artifact presence is metadata only; the monitoring API does not deserialize or verify binary integrity. Synthetic results are demonstration-only.</p>{renderModels()}</>}
    </>}
  </main></div>;
}

export default AdminIntelligence;
