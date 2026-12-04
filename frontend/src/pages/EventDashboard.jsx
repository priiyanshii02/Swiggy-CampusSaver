import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import EventCard from "../components/EventCard";
import Navbar from "../components/Navbar";
import { getEvents } from "../services/api";

const getOrganizerName = () => {
  try {
    return JSON.parse(localStorage.getItem("user") || "null")?.full_name
      || "Event Organizer";
  } catch {
    return "Event Organizer";
  }
};

const getLocalDate = () => {
  const now = new Date();
  return new Date(now.getTime() - now.getTimezoneOffset() * 60000)
    .toISOString()
    .slice(0, 10);
};

function EventDashboard() {
  const [events, setEvents] = useState(null);
  const [error, setError] = useState("");
  const [today] = useState(getLocalDate);

  useEffect(() => {
    const controller = new AbortController();
    getEvents({}, controller.signal)
      .then(setEvents)
      .catch((requestError) => {
        if (requestError.name !== "AbortError") setError(requestError.message);
      });
    return () => controller.abort();
  }, []);

  const upcoming = events?.filter(
    (event) => event.event_date >= today
      && !["completed", "cancelled"].includes(event.status),
  ) || [];
  const countForStatus = (eventStatus) =>
    events?.filter((event) => event.status === eventStatus).length || 0;

  return (
    <div className="min-h-screen bg-orange-50">
      <Navbar />
      <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8">
        <header className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <p className="text-sm font-semibold uppercase tracking-wide text-orange-600">
              Event organizer
            </p>
            <h1 className="mt-1 text-3xl font-bold text-slate-900">
              Welcome, {getOrganizerName()}
            </h1>
            <p className="mt-2 text-slate-600">
              Plan campus events and keep their details in one place.
            </p>
          </div>
          <div className="flex flex-wrap gap-3">
            <Link
              to="/events"
              className="rounded-lg border border-orange-200 px-4 py-2.5 font-semibold text-orange-700 hover:bg-orange-50"
            >
              My events
            </Link>
            <Link
              to="/events/new"
              className="rounded-lg bg-orange-600 px-4 py-2.5 font-semibold text-white hover:bg-orange-700"
            >
              Create event
            </Link>
          </div>
        </header>

        {error && <p role="alert" className="mt-6 rounded-xl bg-red-50 p-4 text-red-800">{error}</p>}
        {events === null && !error && (
          <p role="status" className="py-14 text-center text-slate-600">
            Loading your event dashboard...
          </p>
        )}
        {events && (
          <>
            <section className="mt-7 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              {[
                ["Total events", events.length],
                ["Upcoming", upcoming.length],
                ["Completed", countForStatus("completed")],
                ["Cancelled", countForStatus("cancelled")],
              ].map(([label, count]) => (
                <article key={label} className="rounded-xl bg-white p-5 shadow-sm">
                  <p className="text-sm text-slate-500">{label}</p>
                  <p className="mt-1 text-3xl font-bold text-slate-900">{count}</p>
                </article>
              ))}
            </section>

            <section className="mt-8">
              <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
                <div>
                  <h2 className="text-2xl font-bold text-slate-900">
                    Upcoming events
                  </h2>
                  <p className="mt-1 text-slate-600">
                    Events scheduled for today or later.
                  </p>
                </div>
                <Link
                  to="/events"
                  className="text-sm font-semibold text-orange-700 hover:text-orange-800"
                >
                  Browse all events →
                </Link>
              </div>
              {upcoming.length === 0 && (
                <div className="rounded-2xl bg-white p-8 text-center shadow-sm">
                  <h3 className="text-lg font-semibold text-slate-900">
                    No upcoming events
                  </h3>
                  <p className="mt-2 text-slate-600">
                    Create an event to start organizing campus activities.
                  </p>
                </div>
              )}
              {upcoming.slice(0, 3).map((event) => (
                <div key={event.id} className="mb-4">
                  <EventCard event={event} />
                </div>
              ))}
            </section>
          </>
        )}
      </main>
    </div>
  );
}

export default EventDashboard;
