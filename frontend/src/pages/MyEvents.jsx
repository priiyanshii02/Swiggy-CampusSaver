import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import EventCard from "../components/EventCard";
import Navbar from "../components/Navbar";
import { getEvents } from "../services/api";

const eventStatuses = [
  ["", "All statuses"],
  ["draft", "Draft"],
  ["open", "Open"],
  ["confirmed", "Confirmed"],
  ["completed", "Completed"],
  ["cancelled", "Cancelled"],
];

function MyEvents() {
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [response, setResponse] = useState(null);
  const key = `${search}:${statusFilter}`;
  const currentResponse = response?.key === key ? response : null;

  useEffect(() => {
    const controller = new AbortController();
    getEvents({ q: search.trim(), status: statusFilter }, controller.signal)
      .then((events) => setResponse({ key, events, error: "" }))
      .catch((requestError) => {
        if (requestError.name !== "AbortError") {
          setResponse({ key, events: null, error: requestError.message });
        }
      });
    return () => controller.abort();
  }, [key, search, statusFilter]);

  const events = currentResponse?.events ?? null;
  const error = currentResponse?.error || "";

  return (
    <div className="min-h-screen bg-orange-50">
      <Navbar />
      <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8">
        <Link
          to="/event-dashboard"
          className="text-sm font-semibold text-orange-700 hover:text-orange-800"
        >
          ← Event dashboard
        </Link>
        <header className="mt-5 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <p className="text-sm font-semibold uppercase tracking-wide text-orange-600">
              Event organizer
            </p>
            <h1 className="mt-1 text-3xl font-bold text-slate-900">My Events</h1>
          </div>
          <Link
            to="/events/new"
            className="inline-flex justify-center rounded-lg bg-orange-600 px-4 py-2.5 font-semibold text-white hover:bg-orange-700"
          >
            Create event
          </Link>
        </header>

        <section className="mt-6 grid gap-3 sm:grid-cols-[1fr_14rem]">
          <label className="space-y-1 text-sm font-medium text-slate-700">
            Search events
            <input
              type="search"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Name, venue, campus, or food requirements"
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2.5"
            />
          </label>
          <label className="space-y-1 text-sm font-medium text-slate-700">
            Filter by status
            <select
              value={statusFilter}
              onChange={(event) => setStatusFilter(event.target.value)}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2.5"
            >
              {eventStatuses.map(([value, label]) => (
                <option key={value || "all"} value={value}>{label}</option>
              ))}
            </select>
          </label>
        </section>

        {error && <p role="alert" className="mt-6 rounded-xl bg-red-50 p-4 text-red-800">{error}</p>}
        {events === null && !error && (
          <p role="status" className="py-14 text-center text-slate-600">
            Loading events...
          </p>
        )}
        {events?.length === 0 && (
          <div className="mt-6 rounded-2xl bg-white p-8 text-center shadow-sm">
            <h2 className="text-xl font-semibold text-slate-900">No events found</h2>
            <p className="mt-2 text-slate-600">
              Create an event or adjust the search and status filters.
            </p>
          </div>
        )}
        {events?.length > 0 && (
          <section className="mt-6 space-y-4">
            {events.map((event) => <EventCard key={event.id} event={event} />)}
          </section>
        )}
      </main>
    </div>
  );
}

export default MyEvents;
