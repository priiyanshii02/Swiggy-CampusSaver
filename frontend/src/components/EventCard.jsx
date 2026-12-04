import { Link } from "react-router-dom";

import EventStatusBadge from "./EventStatusBadge";

const formatDate = (eventDate) =>
  new Date(`${eventDate}T00:00:00`).toLocaleDateString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
  });

const formatBudget = (value) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(Number(value));

function EventCard({ event }) {
  return (
    <article className="rounded-2xl bg-white p-5 shadow-sm">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-sm font-semibold text-orange-700">
            {formatDate(event.event_date)} · {event.start_time.slice(0, 5)}
            {"–"}
            {event.end_time.slice(0, 5)}
          </p>
          <h2 className="mt-1 text-xl font-bold text-slate-900">
            {event.event_name}
          </h2>
        </div>
        <EventStatusBadge status={event.status} />
      </header>
      <dl className="mt-4 grid grid-cols-2 gap-3 text-sm sm:grid-cols-3">
        <div>
          <dt className="text-slate-500">Venue</dt>
          <dd className="font-medium text-slate-800">{event.venue}</dd>
        </div>
        <div>
          <dt className="text-slate-500">Campus</dt>
          <dd className="font-medium text-slate-800">{event.campus_location}</dd>
        </div>
        <div>
          <dt className="text-slate-500">Expected attendees</dt>
          <dd className="font-medium text-slate-800">
            {event.expected_attendees.toLocaleString()}
          </dd>
        </div>
        <div>
          <dt className="text-slate-500">Budget</dt>
          <dd className="font-medium text-slate-800">
            {formatBudget(event.budget)}
          </dd>
        </div>
      </dl>
      <Link
        to={`/events/${event.id}`}
        className="mt-5 inline-flex rounded-lg border border-orange-200 px-4 py-2 text-sm font-semibold text-orange-700 hover:bg-orange-50"
      >
        View event
      </Link>
    </article>
  );
}

export default EventCard;
