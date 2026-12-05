import { useEffect, useState } from "react";
import Navbar from "../../components/Navbar";
import { ErrorState, LoadingState, SectionHeading, SourceBadge, StatCard } from "../../components/ai/States";
import { LineChart } from "../../components/analytics/Charts";
import { getDemandForecast, getDemandModelInfo, getMyRestaurantProfile, getSurplusForecast, getSurplusModelInfo } from "../../services/api";
import { formatDateOnly, formatQuantity, localBusinessDate } from "../../utils/formatters";

const types = { demand: { title: "Demand forecast", getForecast: getDemandForecast, getInfo: getDemandModelInfo, metric: "predicted_booked_quantity", label: "Predicted recorded bookings", semantics: "This estimates recorded booking quantities, not unconstrained customer demand. Unobserved stockouts and listing exposure are not captured." }, surplus: { title: "Surplus prediction", getForecast: getSurplusForecast, getInfo: getSurplusModelInfo, metric: "predicted_surplus_quantity", label: "Predicted listed surplus", semantics: "This predicts listed surplus supply from historical opening stock, not total food waste. It never creates listings or changes inventory." } };

function ForecastPage({ kind = "demand" }) {
  const config = types[kind] || types.demand;
  const [profileRequest, setProfileRequest] = useState(null);
  const [source, setSource] = useState("actual");
  const [startDate, setStartDate] = useState(localBusinessDate());
  const [horizon, setHorizon] = useState(7);
  const [retry, setRetry] = useState(0);
  const profileKey = String(retry);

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
  const profileError = profile?.error || null;
  const forecastKey = JSON.stringify([restaurant?.restaurant_id, source, startDate, horizon, retry]);
  const [forecastRequest, setForecastRequest] = useState(null);

  useEffect(() => {
    if (!restaurant?.restaurant_id) return undefined;
    const controller = new AbortController();
    const args = { restaurant_id: restaurant.restaurant_id, source, start_date: startDate, horizon };
    Promise.allSettled([config.getForecast(args, controller.signal), config.getInfo({ restaurant_id: restaurant.restaurant_id, source }, controller.signal)])
      .then(([forecast, info]) => {
        if (controller.signal.aborted) return;
        setForecastRequest({
          key: forecastKey,
          data: forecast.status === "fulfilled" ? forecast.value : null,
          error: forecast.status === "rejected" ? forecast.reason : null,
          modelInfo: info.status === "fulfilled" ? info.value : null,
          infoError: info.status === "rejected" ? info.reason : null,
        });
      });
    return () => controller.abort();
  }, [restaurant?.restaurant_id, source, startDate, horizon, retry, config, forecastKey]);
  const currentForecast = forecastRequest?.key === forecastKey ? forecastRequest : null;
  const data = currentForecast?.data || null;
  const modelInfo = currentForecast?.modelInfo || null;
  const error = profileError || currentForecast?.error || null;
  const infoError = currentForecast?.infoError || null;
  const loading = !profile && !profileError || Boolean(restaurant && !currentForecast);
  const forecasts = data?.forecasts || [];
  const metrics = modelInfo?.selected_metrics || {};

  return <div className="min-h-screen bg-orange-50"><Navbar /><main className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
    <SectionHeading eyebrow="Restaurant partner · advisory forecast" title={config.title} />
    <p className="mb-5 max-w-3xl text-sm leading-6 text-slate-600">{config.semantics} Forecasts are advisory and do not update operational records.</p>
    {restaurant && <p className="mb-4 text-sm text-slate-600">{restaurant.restaurant_name} · {restaurant.campus_location} · Restaurant #{restaurant.restaurant_id}</p>}
    <div className="mb-5 flex flex-wrap items-end gap-3 rounded-2xl bg-white p-4 shadow-sm">
      <label className="grid gap-1 text-xs font-semibold text-slate-600">Start date<input type="date" min={localBusinessDate()} value={startDate} onChange={(e) => setStartDate(e.target.value)} className="rounded-lg border p-2 text-sm" /></label>
      <label className="grid gap-1 text-xs font-semibold text-slate-600">Horizon<select value={horizon} onChange={(e) => setHorizon(Number(e.target.value))} className="rounded-lg border p-2 text-sm">{[1, 7, 14, 30].map((day) => <option key={day} value={day}>{day} days</option>)}</select></label>
      <label className="grid gap-1 text-xs font-semibold text-slate-600">Dataset source<select value={source} onChange={(e) => setSource(e.target.value)} className="rounded-lg border p-2 text-sm"><option value="actual">Actual data</option><option value="synthetic">Synthetic demonstration</option></select></label>
      <button type="button" disabled={!startDate || loading} onClick={() => setRetry((value) => value + 1)} className="rounded-lg bg-orange-600 px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-50">Run forecast</button>
    </div>
    {source === "synthetic" && <p className="mb-4 rounded-xl border border-violet-200 bg-violet-50 p-3 text-sm text-violet-900">Synthetic demonstration forecasts are isolated from actual data and must not guide operational inventory or pricing decisions.</p>}
    {loading && <LoadingState label="Loading model information and forecast…" />}
    {!restaurant && !error && <LoadingState label="Loading your restaurant profile…" />}
    {error && <ErrorState error={error} onRetry={() => setRetry((n) => n + 1)} />}
    {infoError && <ErrorState error={infoError} onRetry={() => setRetry((n) => n + 1)} />}
    {!loading && data && <>
      <div className="mb-5 flex flex-wrap items-center gap-3"><SourceBadge source={data.dataset_source} demonstrationOnly={data.demonstration_only} /><span className="text-sm text-slate-600">{data.advisory_note}</span></div>
      {modelInfo && <div className="mb-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-4"><StatCard label="Selected model" value={modelInfo.model_type?.replaceAll("_", " ")} /><StatCard label="Model version" value={modelInfo.model_version} /><StatCard label="MAE" value={metrics.mae == null ? "Unavailable" : formatQuantity(metrics.mae)} /><StatCard label="RMSE · R²" value={`${metrics.rmse == null ? "Unavailable" : formatQuantity(metrics.rmse)} · ${metrics.r2 == null ? "Unavailable" : Number(metrics.r2).toFixed(3)}`} note="Evaluation values use the model registry's reported holdout." /></div>}
      {!forecasts.length ? <p className="rounded-xl bg-white p-6 text-slate-600">No forecast points were returned for this range.</p> : <LineChart title={config.title} data={forecasts.map((item) => ({ period: formatDateOnly(item.date), [config.metric]: item[config.metric] }))} series={[{ key: config.metric, label: config.label }]} />}
      <div className="mt-5 overflow-x-auto rounded-2xl bg-white p-4 shadow-sm"><table className="w-full min-w-[420px] text-left text-sm"><thead><tr className="border-b text-slate-500"><th className="p-2">Date</th><th className="p-2">{config.label}</th></tr></thead><tbody>{forecasts.map((item) => <tr key={item.date} className="border-b border-slate-100"><td className="p-2">{formatDateOnly(item.date)}</td><td className="p-2 font-semibold">{formatQuantity(item[config.metric])}</td></tr>)}</tbody></table></div>
    </>}
  </main></div>;
}

export default ForecastPage;
