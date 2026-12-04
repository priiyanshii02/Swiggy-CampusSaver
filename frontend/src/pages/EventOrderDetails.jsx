import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import Navbar from "../components/Navbar";
import { getEventOrderDetails, updateEventOrderStatus } from "../services/api";

const money = (amount) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(Number(amount));

function EventOrderDetails() {
  const { orderId } = useParams();
  const [order, setOrder] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  let user = null;
  try {
    user = JSON.parse(localStorage.getItem("user") || "null");
  } catch {
    user = null;
  }
  const isOrganizer = user?.role === "event_organizer";
  const partnerNextStatus = {
    confirmed: "preparing",
    preparing: "ready",
    ready: "completed",
  }[order?.status];

  useEffect(() => {
    const controller = new AbortController();
    getEventOrderDetails(orderId, controller.signal)
      .then(setOrder)
      .catch((requestError) => {
        if (requestError.name !== "AbortError") setError(requestError.message);
      })
      .finally(() => setLoading(false));
    return () => controller.abort();
  }, [orderId]);

  const setStatus = async (nextStatus) => {
    setSaving(true);
    setError("");
    try {
      setOrder(await updateEventOrderStatus(order.id, nextStatus));
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="min-h-screen bg-orange-50">
      <Navbar />
      <main className="mx-auto max-w-4xl px-4 py-8 sm:px-6 lg:px-8">
        <Link
          to={isOrganizer && order ? `/events/${order.event_id}/quotations` : "/restaurant-quotations"}
          className="text-sm font-semibold text-orange-700"
        >
          ← Back to event quotations
        </Link>
        {loading && <p role="status" className="py-12 text-center">Loading event order...</p>}
        {error && <p role="alert" className="mt-5 rounded-xl bg-red-50 p-4 text-red-800">{error}</p>}
        {order && (
          <article className="mt-5 rounded-2xl bg-white p-5 shadow-sm sm:p-8">
            <header className="flex flex-wrap items-start justify-between gap-4">
              <div>
                <p className="text-sm font-semibold uppercase tracking-wide text-orange-600">Event order #{order.id}</p>
                <h1 className="mt-1 text-2xl font-bold text-slate-900">{order.event_name}</h1>
              </div>
              <span className="rounded-full bg-emerald-50 px-4 py-2 font-semibold capitalize text-emerald-800">
                {order.status.replaceAll("_", " ")}
              </span>
            </header>
            <dl className="mt-6 grid gap-4 sm:grid-cols-2">
              {[
                ["Restaurant", order.restaurant_name],
                ["Accepted quotation", `#${order.accepted_quotation_id}`],
                ["Order total", money(order.total_amount)],
                ["Created", new Date(order.created_at).toLocaleString()],
              ].map(([label, value]) => (
                <div key={label} className="rounded-xl bg-slate-50 p-4">
                  <dt className="text-sm text-slate-500">{label}</dt>
                  <dd className="mt-1 font-semibold text-slate-900">{value}</dd>
                </div>
              ))}
            </dl>
            <div className="mt-6 flex flex-wrap gap-3 border-t border-slate-100 pt-5">
              {!isOrganizer && partnerNextStatus && (
                <button type="button" disabled={saving} onClick={() => setStatus(partnerNextStatus)} className="rounded-lg bg-orange-600 px-4 py-2.5 font-semibold text-white disabled:opacity-50">
                  Mark {partnerNextStatus.replaceAll("_", " ")}
                </button>
              )}
              {isOrganizer && order.status === "confirmed" && (
                <button type="button" disabled={saving} onClick={() => setStatus("cancelled")} className="rounded-lg border border-red-200 px-4 py-2.5 font-semibold text-red-700 disabled:opacity-50">
                  Cancel event order
                </button>
              )}
              <Link to={`/quotations/${order.accepted_quotation_id}`} className="rounded-lg border border-orange-200 px-4 py-2.5 font-semibold text-orange-700">
                View accepted quotation
              </Link>
            </div>
          </article>
        )}
      </main>
    </div>
  );
}

export default EventOrderDetails;
