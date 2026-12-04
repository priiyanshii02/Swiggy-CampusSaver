import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import Navbar from "../components/Navbar";
import {
  acceptQuotation,
  createQuotationRequests,
  getEvent,
  getEventOrder,
  getEventQuotations,
  getRestaurantDirectory,
  updateQuotationStatus,
} from "../services/api";

const money = (amount) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(Number(amount));

function OrganizerQuotations() {
  const { eventId } = useParams();
  const [event, setEvent] = useState(null);
  const [restaurants, setRestaurants] = useState([]);
  const [quotations, setQuotations] = useState([]);
  const [order, setOrder] = useState(null);
  const [selectedRestaurants, setSelectedRestaurants] = useState([]);
  const [requirements, setRequirements] = useState("");
  const [quantities, setQuantities] = useState("{}");
  const [fulfillment, setFulfillment] = useState("delivery");
  const [fulfillmentDetails, setFulfillmentDetails] = useState("");
  const [budget, setBudget] = useState("");
  const [dietaryPreferences, setDietaryPreferences] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    Promise.all([
      getEvent(eventId, controller.signal),
      getRestaurantDirectory(controller.signal),
      getEventQuotations(eventId, controller.signal),
    ])
      .then(async ([eventData, restaurantData, quotationData]) => ({
        eventData,
        restaurantData,
        quotationData,
        orderData: quotationData.some(
          (quotation) => quotation.status === "accepted",
        )
          ? await getEventOrder(eventId, controller.signal)
          : null,
      }))
      .then(({ eventData, restaurantData, quotationData, orderData }) => {
        setEvent(eventData);
        setRestaurants(restaurantData);
        setQuotations(quotationData);
        setOrder(orderData);
        setRequirements(eventData.food_requirements);
        setQuantities(JSON.stringify({
          meal: eventData.expected_attendees,
        }, null, 2));
        setBudget(eventData.budget);
        setDietaryPreferences(eventData.dietary_preferences || "");
        setFulfillmentDetails(
          `${eventData.venue}, ${eventData.campus_location}`,
        );
      })
      .catch((requestError) => {
        if (requestError.name !== "AbortError") setError(requestError.message);
      })
      .finally(() => setLoading(false));
    return () => controller.abort();
  }, [eventId]);

  const toggleRestaurant = (restaurantId) => {
    setSelectedRestaurants((selected) => (
      selected.includes(restaurantId)
        ? selected.filter((id) => id !== restaurantId)
        : [...selected, restaurantId]
    ));
  };

  const handleSendRequests = async (eventSubmit) => {
    eventSubmit.preventDefault();
    setSaving(true);
    setError("");
    setNotice("");
    try {
      const requiredQuantities = JSON.parse(quantities);
      const created = await createQuotationRequests(eventId, {
        restaurant_ids: selectedRestaurants,
        food_requirements: requirements,
        required_quantities: requiredQuantities,
        dietary_preferences: dietaryPreferences || null,
        fulfillment_type: fulfillment,
        fulfillment_details: fulfillmentDetails,
        budget: budget === "" ? null : Number(budget),
      });
      setSelectedRestaurants([]);
      setNotice(`Request sent to ${created.length} restaurant${created.length === 1 ? "" : "s"}.`);
    } catch (requestError) {
      setError(
        requestError instanceof SyntaxError
          ? "Required quantities must be valid JSON, such as {\"lunch\": 100}."
          : requestError.message,
      );
    } finally {
      setSaving(false);
    }
  };

  const handleQuotationAction = async (quotationId, action) => {
    setSaving(true);
    setError("");
    setNotice("");
    try {
      if (action === "accept") {
        const acceptedOrder = await acceptQuotation(quotationId);
        setOrder(acceptedOrder);
        setNotice("Quotation accepted. The event order is now confirmed.");
      } else {
        await updateQuotationStatus(quotationId, action);
      }
      const updated = await getEventQuotations(eventId);
      setQuotations(updated);
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="min-h-screen bg-orange-50">
      <Navbar />
      <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8">
        <Link to={`/events/${eventId}`} className="text-sm font-semibold text-orange-700">
          ← Event details
        </Link>
        {loading && <p role="status" className="py-12 text-center">Loading quotation workflow...</p>}
        {error && <p role="alert" className="mt-5 rounded-xl bg-red-50 p-4 text-red-800">{error}</p>}
        {!loading && event && (
          <>
            <header className="mt-5 flex flex-wrap items-end justify-between gap-4">
              <div>
                <p className="text-sm font-semibold uppercase tracking-wide text-orange-600">
                  Bulk food quotations
                </p>
                <h1 className="mt-1 text-3xl font-bold text-slate-900">
                  {event.event_name}
                </h1>
                <p className="mt-2 text-slate-600">
                  Invite restaurants, compare their offers, and choose the best fit.
                </p>
              </div>
              {order && (
                <Link
                  to={`/event-orders/${order.id}`}
                  className="rounded-lg bg-emerald-700 px-4 py-2.5 font-semibold text-white"
                >
                  Track event order
                </Link>
              )}
            </header>

            {notice && <p role="status" className="mt-5 rounded-xl bg-emerald-50 p-4 text-emerald-800">{notice}</p>}
            <section className="mt-7 rounded-2xl bg-white p-5 shadow-sm sm:p-7">
              <h2 className="text-xl font-bold text-slate-900">Send quotation requests</h2>
              <p className="mt-1 text-sm text-slate-600">
                Each selected approved restaurant receives a private request.
              </p>
              <form onSubmit={handleSendRequests} className="mt-5 space-y-5">
                <fieldset>
                  <legend className="mb-2 font-semibold text-slate-800">Restaurants</legend>
                  {restaurants.length === 0 && (
                    <p className="text-sm text-slate-600">No approved restaurants are available yet.</p>
                  )}
                  <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
                    {restaurants.map((restaurant) => (
                      <label key={restaurant.id} className="flex items-start gap-3 rounded-xl border border-slate-200 p-3">
                        <input
                          type="checkbox"
                          checked={selectedRestaurants.includes(restaurant.id)}
                          onChange={() => toggleRestaurant(restaurant.id)}
                          className="mt-1 accent-orange-600"
                        />
                        <span>
                          <span className="block font-semibold text-slate-900">{restaurant.restaurant_name}</span>
                          <span className="text-sm text-slate-500">{restaurant.campus_location}</span>
                        </span>
                      </label>
                    ))}
                  </div>
                </fieldset>
                <div className="grid gap-4 md:grid-cols-2">
                  <label className="text-sm font-semibold text-slate-700">
                    Food requirements
                    <textarea
                      required
                      value={requirements}
                      onChange={(input) => setRequirements(input.target.value)}
                      rows={3}
                      className="mt-1 block w-full rounded-lg border border-slate-300 p-3 font-normal"
                    />
                  </label>
                  <label className="text-sm font-semibold text-slate-700">
                    Required quantities (JSON by item)
                    <textarea
                      required
                      value={quantities}
                      onChange={(input) => setQuantities(input.target.value)}
                      rows={3}
                      className="mt-1 block w-full rounded-lg border border-slate-300 p-3 font-mono font-normal"
                    />
                  </label>
                  <label className="text-sm font-semibold text-slate-700">
                    Dietary preferences
                    <input
                      value={dietaryPreferences}
                      onChange={(input) => setDietaryPreferences(input.target.value)}
                      className="mt-1 block w-full rounded-lg border border-slate-300 p-3 font-normal"
                    />
                  </label>
                  <label className="text-sm font-semibold text-slate-700">
                    Budget (INR)
                    <input
                      type="number"
                      min="0"
                      step="0.01"
                      value={budget}
                      onChange={(input) => setBudget(input.target.value)}
                      className="mt-1 block w-full rounded-lg border border-slate-300 p-3 font-normal"
                    />
                  </label>
                  <label className="text-sm font-semibold text-slate-700">
                    Fulfillment
                    <select
                      value={fulfillment}
                      onChange={(input) => setFulfillment(input.target.value)}
                      className="mt-1 block w-full rounded-lg border border-slate-300 p-3 font-normal"
                    >
                      <option value="delivery">Delivery</option>
                      <option value="pickup">Pickup</option>
                    </select>
                  </label>
                  <label className="text-sm font-semibold text-slate-700">
                    Delivery or pickup details
                    <input
                      required
                      value={fulfillmentDetails}
                      onChange={(input) => setFulfillmentDetails(input.target.value)}
                      className="mt-1 block w-full rounded-lg border border-slate-300 p-3 font-normal"
                    />
                  </label>
                </div>
                <button
                  type="submit"
                  disabled={
                    saving
                    || selectedRestaurants.length === 0
                    || event.status !== "open"
                    || Boolean(order)
                  }
                  className="rounded-lg bg-orange-600 px-5 py-3 font-semibold text-white hover:bg-orange-700 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  {saving ? "Sending..." : "Send requests"}
                </button>
              </form>
              {event.status !== "open" && (
                <p className="mt-3 text-sm text-amber-800">
                  The event must be open before quotation requests can be sent.
                </p>
              )}
            </section>

            <section className="mt-9">
              <h2 className="text-2xl font-bold text-slate-900">Compare quotations</h2>
              {quotations.length === 0 ? (
                <p className="mt-3 rounded-xl bg-white p-6 text-slate-600">
                  No restaurant quotations have been submitted yet.
                </p>
              ) : (
                <div className="mt-4 grid gap-4 lg:grid-cols-2">
                  {quotations.map((quotation) => (
                    <article key={quotation.id} className="rounded-2xl bg-white p-5 shadow-sm">
                      <header className="flex flex-wrap items-start justify-between gap-3">
                        <div>
                          <h3 className="text-lg font-bold text-slate-900">{quotation.restaurant_name}</h3>
                          <p className="text-sm capitalize text-slate-500">{quotation.status.replaceAll("_", " ")}</p>
                        </div>
                        <p className="text-xl font-bold text-orange-700">{money(quotation.quoted_amount)}</p>
                      </header>
                      <dl className="mt-4 space-y-2 text-sm">
                        <div><dt className="inline font-semibold">Offer: </dt><dd className="inline whitespace-pre-wrap">{quotation.food_details}</dd></div>
                        {quotation.menu_description && <div><dt className="inline font-semibold">Menu: </dt><dd className="inline">{quotation.menu_description}</dd></div>}
                        {quotation.quantity_offered && <div><dt className="inline font-semibold">Quantity: </dt><dd className="inline">{quotation.quantity_offered} {quotation.pricing_unit === "per_person" ? "people" : "items"}</dd></div>}
                        {quotation.preparation_delivery_details && <div><dt className="inline font-semibold">Fulfillment: </dt><dd className="inline">{quotation.preparation_delivery_details}</dd></div>}
                        {quotation.valid_until && <div><dt className="inline font-semibold">Valid until: </dt><dd className="inline">{new Date(quotation.valid_until).toLocaleString()}</dd></div>}
                      </dl>
                      <div className="mt-5 flex flex-wrap gap-2">
                        <Link to={`/quotations/${quotation.id}`} className="rounded-lg border border-slate-200 px-3 py-2 text-sm font-semibold text-slate-700">
                          Details
                        </Link>
                        {["submitted", "under_review"].includes(quotation.status) && !order && (
                          <button
                            type="button"
                            disabled={saving}
                            onClick={() => handleQuotationAction(quotation.id, "accept")}
                            className="rounded-lg bg-emerald-700 px-3 py-2 text-sm font-semibold text-white disabled:opacity-50"
                          >
                            Accept quotation
                          </button>
                        )}
                        {quotation.status === "submitted" && (
                          <button
                            type="button"
                            disabled={saving}
                            onClick={() => handleQuotationAction(quotation.id, "under_review")}
                            className="rounded-lg border border-orange-200 px-3 py-2 text-sm font-semibold text-orange-700 disabled:opacity-50"
                          >
                            Mark under review
                          </button>
                        )}
                        {["submitted", "under_review"].includes(quotation.status) && (
                          <button
                            type="button"
                            disabled={saving}
                            onClick={() => handleQuotationAction(quotation.id, "rejected")}
                            className="rounded-lg border border-red-200 px-3 py-2 text-sm font-semibold text-red-700 disabled:opacity-50"
                          >
                            Reject
                          </button>
                        )}
                      </div>
                    </article>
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

export default OrganizerQuotations;
