import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import Navbar from "../components/Navbar";
import {
  acceptQuotation,
  getQuotation,
  updateQuotationStatus,
} from "../services/api";

const money = (amount) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(Number(amount));

function QuotationDetails() {
  const { quotationId } = useParams();
  const navigate = useNavigate();
  const [quotation, setQuotation] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  let user = null;
  try {
    user = JSON.parse(localStorage.getItem("user") || "null");
  } catch {
    user = null;
  }
  const isOrganizer = user?.role === "event_organizer";

  useEffect(() => {
    const controller = new AbortController();
    getQuotation(quotationId, controller.signal)
      .then(setQuotation)
      .catch((requestError) => {
        if (requestError.name !== "AbortError") setError(requestError.message);
      })
      .finally(() => setLoading(false));
    return () => controller.abort();
  }, [quotationId]);

  const updateStatus = async (nextStatus) => {
    setSaving(true);
    setError("");
    setNotice("");
    try {
      const updated = await updateQuotationStatus(quotation.id, nextStatus);
      setQuotation(updated);
      setNotice("Quotation status updated.");
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setSaving(false);
    }
  };

  const accept = async () => {
    setSaving(true);
    setError("");
    try {
      const order = await acceptQuotation(quotation.id);
      navigate(`/event-orders/${order.id}`);
    } catch (requestError) {
      setError(requestError.message);
      setSaving(false);
    }
  };

  return (
    <div className="min-h-screen bg-orange-50">
      <Navbar />
      <main className="mx-auto max-w-4xl px-4 py-8 sm:px-6 lg:px-8">
        <Link to={isOrganizer ? `/events/${quotation?.event_id}/quotations` : "/restaurant-quotations"} className="text-sm font-semibold text-orange-700">
          ← Back to quotations
        </Link>
        {loading && <p role="status" className="py-12 text-center">Loading quotation...</p>}
        {error && <p role="alert" className="mt-5 rounded-xl bg-red-50 p-4 text-red-800">{error}</p>}
        {notice && <p role="status" className="mt-5 rounded-xl bg-emerald-50 p-4 text-emerald-800">{notice}</p>}
        {quotation && (
          <article className="mt-5 rounded-2xl bg-white p-5 shadow-sm sm:p-8">
            <header className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <p className="text-sm font-semibold uppercase tracking-wide text-orange-600">Quotation #{quotation.id}</p>
                <h1 className="mt-1 text-2xl font-bold text-slate-900">{quotation.restaurant_name}</h1>
              </div>
              <div className="text-right">
                <p className="text-2xl font-bold text-orange-700">{money(quotation.quoted_amount)}</p>
                <p className="text-sm capitalize text-slate-500">{quotation.status.replaceAll("_", " ")}</p>
              </div>
            </header>
            <dl className="mt-6 grid gap-4 sm:grid-cols-2">
              {[
                ["Food details", quotation.food_details],
                ["Menu description", quotation.menu_description || "Not provided"],
                ["Quantity offered", quotation.quantity_offered ? `${quotation.quantity_offered} ${quotation.pricing_unit === "per_person" ? "people" : "items"}` : "Not provided"],
                ["Price per unit", quotation.price_per_unit === null ? "Not provided" : money(quotation.price_per_unit)],
                ["Additional charges", money(quotation.additional_charges)],
                ["Preparation and delivery", quotation.preparation_delivery_details || "Not provided"],
                ["Terms and conditions", quotation.terms_and_conditions || "Not provided"],
                ["Valid until", quotation.valid_until ? new Date(quotation.valid_until).toLocaleString() : "No expiry provided"],
              ].map(([label, value]) => (
                <div key={label} className="rounded-xl bg-slate-50 p-4">
                  <dt className="text-sm text-slate-500">{label}</dt>
                  <dd className="mt-1 whitespace-pre-wrap font-medium text-slate-900">{value}</dd>
                </div>
              ))}
            </dl>
            <div className="mt-6 flex flex-wrap gap-3 border-t border-slate-100 pt-5">
              {isOrganizer && quotation.status === "submitted" && (
                <button type="button" disabled={saving} onClick={() => updateStatus("under_review")} className="rounded-lg border border-orange-200 px-4 py-2.5 font-semibold text-orange-700 disabled:opacity-50">
                  Mark under review
                </button>
              )}
              {isOrganizer && ["submitted", "under_review"].includes(quotation.status) && (
                <>
                  <button type="button" disabled={saving} onClick={accept} className="rounded-lg bg-emerald-700 px-4 py-2.5 font-semibold text-white disabled:opacity-50">
                    Accept quotation
                  </button>
                  <button type="button" disabled={saving} onClick={() => updateStatus("rejected")} className="rounded-lg border border-red-200 px-4 py-2.5 font-semibold text-red-700 disabled:opacity-50">
                    Reject
                  </button>
                </>
              )}
              {!isOrganizer && ["submitted", "under_review"].includes(quotation.status) && (
                <button type="button" disabled={saving} onClick={() => updateStatus("withdrawn")} className="rounded-lg border border-red-200 px-4 py-2.5 font-semibold text-red-700 disabled:opacity-50">
                  Withdraw quotation
                </button>
              )}
            </div>
          </article>
        )}
      </main>
    </div>
  );
}

export default QuotationDetails;
