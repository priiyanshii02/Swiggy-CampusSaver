import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import Navbar from "../components/Navbar";
import {
  getRestaurantEventOrders,
  getRestaurantQuotationRequests,
  getRestaurantQuotations,
  submitQuotation,
} from "../services/api";

const money = (amount) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(Number(amount));

function QuotationSubmissionForm({ request, onSubmitted }) {
  const [foodDetails, setFoodDetails] = useState("");
  const [menuDescription, setMenuDescription] = useState("");
  const [quantity, setQuantity] = useState(String(request.number_of_attendees));
  const [unitPrice, setUnitPrice] = useState("");
  const [charges, setCharges] = useState("0");
  const [fulfillmentDetails, setFulfillmentDetails] = useState("");
  const [terms, setTerms] = useState("");
  const [validUntil, setValidUntil] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  const quotedTotal = (
    Number(quantity || 0) * Number(unitPrice || 0) + Number(charges || 0)
  ).toFixed(2);

  const handleSubmit = async (event) => {
    event.preventDefault();
    setSaving(true);
    setError("");
    try {
      if (!validUntil) throw new Error("Choose when this quotation expires.");
      await submitQuotation(request.id, {
        quoted_amount: Number(quotedTotal),
        food_details: foodDetails,
        menu_description: menuDescription || null,
        quantity_offered: Number(quantity),
        pricing_unit: "per_item",
        price_per_unit: Number(unitPrice),
        additional_charges: Number(charges),
        preparation_delivery_details: fulfillmentDetails,
        terms_and_conditions: terms || null,
        valid_until: new Date(validUntil).toISOString(),
      });
      onSubmitted();
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setSaving(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="mt-4 rounded-xl bg-slate-50 p-4">
      <h4 className="font-semibold text-slate-900">Submit your offer</h4>
      {error && <p role="alert" className="mt-2 text-sm text-red-700">{error}</p>}
      <div className="mt-3 grid gap-3 sm:grid-cols-2">
        <label className="text-sm font-medium">
          Food and item details
          <textarea required value={foodDetails} onChange={(input) => setFoodDetails(input.target.value)} rows={2} className="mt-1 block w-full rounded-lg border border-slate-300 p-2" />
        </label>
        <label className="text-sm font-medium">
          Menu description
          <textarea value={menuDescription} onChange={(input) => setMenuDescription(input.target.value)} rows={2} className="mt-1 block w-full rounded-lg border border-slate-300 p-2" />
        </label>
        <label className="text-sm font-medium">
          Quantity offered
          <input required type="number" min="1" value={quantity} onChange={(input) => setQuantity(input.target.value)} className="mt-1 block w-full rounded-lg border border-slate-300 p-2" />
        </label>
        <label className="text-sm font-medium">
          Price per item (INR)
          <input required type="number" min="0" step="0.01" value={unitPrice} onChange={(input) => setUnitPrice(input.target.value)} className="mt-1 block w-full rounded-lg border border-slate-300 p-2" />
        </label>
        <label className="text-sm font-medium">
          Additional charges (INR)
          <input required type="number" min="0" step="0.01" value={charges} onChange={(input) => setCharges(input.target.value)} className="mt-1 block w-full rounded-lg border border-slate-300 p-2" />
        </label>
        <label className="text-sm font-medium">
          Quotation total (INR)
          <input readOnly value={quotedTotal} className="mt-1 block w-full rounded-lg border border-slate-200 bg-slate-100 p-2" />
        </label>
        <label className="text-sm font-medium">
          Preparation and delivery details
          <input required value={fulfillmentDetails} onChange={(input) => setFulfillmentDetails(input.target.value)} className="mt-1 block w-full rounded-lg border border-slate-300 p-2" />
        </label>
        <label className="text-sm font-medium">
          Valid until
          <input required type="datetime-local" value={validUntil} onChange={(input) => setValidUntil(input.target.value)} className="mt-1 block w-full rounded-lg border border-slate-300 p-2" />
        </label>
        <label className="text-sm font-medium sm:col-span-2">
          Terms and conditions
          <textarea value={terms} onChange={(input) => setTerms(input.target.value)} rows={2} className="mt-1 block w-full rounded-lg border border-slate-300 p-2" />
        </label>
      </div>
      <button type="submit" disabled={saving} className="mt-4 rounded-lg bg-orange-600 px-4 py-2.5 font-semibold text-white disabled:opacity-50">
        {saving ? "Submitting..." : "Submit quotation"}
      </button>
    </form>
  );
}

function RestaurantQuotations() {
  const [requests, setRequests] = useState([]);
  const [quotations, setQuotations] = useState([]);
  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    Promise.all([
      getRestaurantQuotationRequests({}, controller.signal),
      getRestaurantQuotations({}, controller.signal),
      getRestaurantEventOrders(controller.signal),
    ])
      .then(([requestItems, quoteItems, orderItems]) => {
        setRequests(requestItems);
        setQuotations(quoteItems);
        setOrders(orderItems);
      })
      .catch((requestError) => {
        if (requestError.name !== "AbortError") setError(requestError.message);
      })
      .finally(() => setLoading(false));
    return () => controller.abort();
  }, []);

  const refresh = () => {
    Promise.all([
      getRestaurantQuotationRequests(),
      getRestaurantQuotations(),
      getRestaurantEventOrders(),
    ])
      .then(([requestItems, quoteItems, orderItems]) => {
        setRequests(requestItems);
        setQuotations(quoteItems);
        setOrders(orderItems);
      })
      .catch((requestError) => setError(requestError.message));
  };

  return (
    <div className="min-h-screen bg-orange-50">
      <Navbar />
      <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8">
        <header>
          <p className="text-sm font-semibold uppercase tracking-wide text-orange-600">Restaurant partner</p>
          <h1 className="mt-1 text-3xl font-bold text-slate-900">Bulk quotation requests</h1>
          <p className="mt-2 text-slate-600">Review event requirements, submit offers, and track accepted event orders.</p>
        </header>
        {error && <p role="alert" className="mt-5 rounded-xl bg-red-50 p-4 text-red-800">{error}</p>}
        {loading && <p role="status" className="py-12 text-center text-slate-600">Loading quotation requests...</p>}
        {!loading && (
          <>
            <section className="mt-7">
              <h2 className="text-2xl font-bold text-slate-900">Requests for your restaurant</h2>
              {requests.length === 0 ? (
                <p className="mt-3 rounded-xl bg-white p-6 text-slate-600">No quotation requests are available.</p>
              ) : (
                <div className="mt-4 space-y-4">
                  {requests.map((request) => (
                    <article key={request.id} className="rounded-2xl bg-white p-5 shadow-sm">
                      <header className="flex flex-wrap items-start justify-between gap-3">
                        <div>
                          <h3 className="text-lg font-bold text-slate-900">{request.event_name}</h3>
                          <p className="text-sm text-slate-500">Request #{request.id} · {request.status.replaceAll("_", " ")}</p>
                        </div>
                        <span className="rounded-full bg-orange-50 px-3 py-1 text-sm font-semibold text-orange-800">
                          Budget {money(request.budget)}
                        </span>
                      </header>
                      <dl className="mt-4 grid gap-3 text-sm sm:grid-cols-2">
                        <div><dt className="font-semibold">Food requirements</dt><dd className="whitespace-pre-wrap text-slate-600">{request.food_requirements}</dd></div>
                        <div><dt className="font-semibold">Quantity requirements</dt><dd className="text-slate-600">{Object.entries(request.required_quantities).map(([name, count]) => `${name}: ${count}`).join(", ")}</dd></div>
                        <div><dt className="font-semibold">Event date and time</dt><dd className="text-slate-600">{request.event_date} · {request.start_time.slice(0, 5)}–{request.end_time.slice(0, 5)}</dd></div>
                        <div><dt className="font-semibold">Venue / fulfillment</dt><dd className="text-slate-600">{request.venue}, {request.campus_location} · {request.fulfillment_type}: {request.fulfillment_details}</dd></div>
                        <div><dt className="font-semibold">Attendees / dietary</dt><dd className="text-slate-600">{request.number_of_attendees} · {request.dietary_preferences || "No preferences specified"}</dd></div>
                        {request.additional_instructions && <div><dt className="font-semibold">Additional instructions</dt><dd className="text-slate-600">{request.additional_instructions}</dd></div>}
                      </dl>
                      {request.status === "requested" && (
                        <QuotationSubmissionForm request={request} onSubmitted={refresh} />
                      )}
                    </article>
                  ))}
                </div>
              )}
            </section>

            <section className="mt-9">
              <h2 className="text-2xl font-bold text-slate-900">Your quotations</h2>
              {quotations.length === 0 ? (
                <p className="mt-3 rounded-xl bg-white p-6 text-slate-600">You have not submitted a quotation yet.</p>
              ) : (
                <div className="mt-4 grid gap-3 sm:grid-cols-2">
                  {quotations.map((quotation) => (
                    <article key={quotation.id} className="flex items-center justify-between gap-4 rounded-xl bg-white p-4 shadow-sm">
                      <div>
                        <p className="font-semibold text-slate-900">{quotation.restaurant_name} · {money(quotation.quoted_amount)}</p>
                        <p className="text-sm capitalize text-slate-500">{quotation.status.replaceAll("_", " ")}</p>
                      </div>
                      <Link to={`/quotations/${quotation.id}`} className="rounded-lg border border-orange-200 px-3 py-2 text-sm font-semibold text-orange-700">Details</Link>
                    </article>
                  ))}
                </div>
              )}
            </section>

            <section className="mt-9">
              <h2 className="text-2xl font-bold text-slate-900">Accepted event orders</h2>
              {orders.length === 0 ? (
                <p className="mt-3 rounded-xl bg-white p-6 text-slate-600">No accepted event orders yet.</p>
              ) : (
                <div className="mt-4 grid gap-3 sm:grid-cols-2">
                  {orders.map((order) => (
                    <Link key={order.id} to={`/event-orders/${order.id}`} className="rounded-xl bg-white p-4 shadow-sm hover:ring-2 hover:ring-orange-200">
                      <p className="font-semibold text-slate-900">{order.event_name}</p>
                      <p className="mt-1 text-sm text-slate-600">Order #{order.id} · {money(order.total_amount)} · <span className="capitalize">{order.status}</span></p>
                    </Link>
                  ))}
                </div>
              )}
            </section>
          </>
        )}
      </main>
    </div>
  );
}

export default RestaurantQuotations;
