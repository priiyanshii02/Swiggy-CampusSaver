import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import EventStatusBadge from "../components/EventStatusBadge";
import Navbar from "../components/Navbar";
import { cancelEvent, getEvent, updateEventStatus } from "../services/api";
import EventRestaurantMatches from "../components/ai/EventRestaurantMatches";

const statusActions = {
  draft: [["open", "Open event"]],
  open: [["confirmed", "Confirm event"]],
  confirmed: [["completed", "Mark completed"]],
};

const formatDate = (eventDate) =>
  new Date(`${eventDate}T00:00:00`).toLocaleDateString(undefined, {
    year: "numeric",
    month: "long",
    day: "numeric",
  });

const formatBudget = (value) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(Number(value));

function EventDetails() {
  const { eventId } = useParams();
  const [event, setEvent] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    getEvent(eventId, controller.signal)
      .then(setEvent)
      .catch((requestError) => {
        if (requestError.name !== "AbortError") setError(requestError.message);
      })
      .finally(() => setLoading(false));
    return () => controller.abort();
  }, [eventId]);

  const handleStatus = async (nextStatus) => {
    setSaving(true);
    setError("");
    setNotice("");
    try {
      setEvent(await updateEventStatus(event.id, nextStatus));
      setNotice("Event status updated.");
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setSaving(false);
    }
  };

  const handleCancel = async () => {
    if (!window.confirm("Cancel this event? This keeps the event record but marks it cancelled.")) {
      return;
    }
    setSaving(true);
    setError("");
    setNotice("");
    try {
      setEvent(await cancelEvent(event.id));
      setNotice("Event cancelled.");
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
          to="/events"
          className="text-sm font-semibold text-orange-700 hover:text-orange-800"
        >
          ← My events
        </Link>
        {loading && <p role="status" className="py-14 text-center text-slate-600">Loading event...</p>}
        {error && <p role="alert" className="mt-5 rounded-xl bg-red-50 p-4 text-red-800">{error}</p>}
        {event && (
          <article className="mt-5 rounded-2xl bg-white p-5 shadow-sm sm:p-8">
            <header className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <p className="text-sm font-semibold uppercase tracking-wide text-orange-600">
                  Campus event #{event.id}
                </p>
                <h1 className="mt-1 text-3xl font-bold text-slate-900">
                  {event.event_name}
                </h1>
              </div>
              <EventStatusBadge status={event.status} />
            </header>
            {event.description && (
              <p className="mt-4 whitespace-pre-wrap text-slate-600">
                {event.description}
              </p>
            )}
            <dl className="mt-6 grid gap-4 sm:grid-cols-2">
              {[
                ["Date", formatDate(event.event_date)],
                ["Time", `${event.start_time.slice(0, 5)}–${event.end_time.slice(0, 5)}`],
                ["Venue", event.venue],
                ["Campus / location", event.campus_location],
                ["Expected attendees", event.expected_attendees.toLocaleString()],
                ["Budget", formatBudget(event.budget)],
                ["Food requirements", event.food_requirements],
                ["Dietary preferences", event.dietary_preferences || "Not specified"],
                ["Special instructions", event.special_instructions || "None"],
              ].map(([label, value]) => (
                <div key={label} className="rounded-xl bg-slate-50 p-4">
                  <dt className="text-sm text-slate-500">{label}</dt>
                  <dd className="mt-1 whitespace-pre-wrap font-medium text-slate-900">
                    {value}
                  </dd>
                </div>
              ))}
            </dl>

            {notice && <p role="status" className="mt-5 text-sm text-emerald-700">{notice}</p>}
            <div className="mt-6 flex flex-wrap gap-3 border-t border-slate-100 pt-5">
              {["draft", "open"].includes(event.status) && (
                <Link
                  to={`/events/${event.id}/edit`}
                  className="rounded-lg border border-orange-200 px-4 py-2.5 font-semibold text-orange-700 hover:bg-orange-50"
                >
                  Edit event
                </Link>
              )}
              {["open", "confirmed"].includes(event.status) && (
                <Link
                  to={`/events/${event.id}/quotations`}
                  className="rounded-lg border border-emerald-200 px-4 py-2.5 font-semibold text-emerald-700 hover:bg-emerald-50"
                >
                  Manage quotations
                </Link>
              )}
              {statusActions[event.status]?.map(([nextStatus, label]) => (
                <button
                  key={nextStatus}
                  type="button"
                  disabled={saving}
                  onClick={() => handleStatus(nextStatus)}
                  className="rounded-lg bg-orange-600 px-4 py-2.5 font-semibold text-white hover:bg-orange-700 disabled:opacity-60"
                >
                  {label}
                </button>
              ))}
              {["draft", "open", "confirmed"].includes(event.status) && (
                <button
                  type="button"
                  disabled={saving}
                  onClick={handleCancel}
                  className="rounded-lg border border-red-200 px-4 py-2.5 font-semibold text-red-700 hover:bg-red-50 disabled:opacity-60"
                >
                  Cancel event
                </button>
              )}
            </div>
            <EventRestaurantMatches event={event} />
          </article>
        )}
      </main>
    </div>
  );
}

export default EventDetails;
