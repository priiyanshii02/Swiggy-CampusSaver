import { useEffect, useState } from "react";

import Navbar from "../components/Navbar";
import { getAdminEvents } from "../services/api";

function AdminEvents() {
  const [data, setData] = useState(null);
  const [q, setQ] = useState("");
  const [eventStatus, setEventStatus] = useState("");
  const [page, setPage] = useState(1);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    getAdminEvents({ q: q || undefined, status: eventStatus || undefined, page, page_size: 10 }, controller.signal)
      .then(setData)
      .catch((requestError) => {
        if (requestError.name !== "AbortError") setError(requestError.message);
      });
    return () => controller.abort();
  }, [q, eventStatus, page]);

  return (
    <div className="min-h-screen bg-slate-50"><Navbar />
      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
        <h1 className="text-3xl font-bold text-slate-900">Campus event management</h1>
        <div className="mt-6 flex flex-wrap gap-3 rounded-xl bg-white p-4 shadow-sm">
          <input value={q} onChange={(event) => setQ(event.target.value)} placeholder="Search event or venue" className="flex-1 rounded-lg border border-slate-300 px-3 py-2" />
          <select value={eventStatus} onChange={(event) => setEventStatus(event.target.value)} className="rounded-lg border border-slate-300 px-3 py-2"><option value="">All statuses</option><option value="draft">Draft</option><option value="open">Open</option><option value="confirmed">Confirmed</option><option value="completed">Completed</option><option value="cancelled">Cancelled</option></select>
        </div>
        {error && <p role="alert" className="mt-4 rounded-xl bg-red-50 p-4 text-red-800">{error}</p>}
        <div className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{data?.items.map((event) => <article key={event.id} className="rounded-xl bg-white p-5 shadow-sm"><p className="text-sm capitalize text-orange-700">{event.status}</p><h2 className="mt-1 text-lg font-bold text-slate-900">{event.event_name}</h2><p className="mt-2 text-sm text-slate-600">{event.event_date} · {event.start_time.slice(0,5)}</p><p className="mt-1 text-sm text-slate-600">{event.venue}</p><p className="mt-3 text-sm"><b>Organizer:</b> {event.organizer_name}</p><p className="text-sm"><b>Attendees:</b> {event.expected_attendees}</p></article>)}</div>
        {!data?.items.length && <p className="mt-5 rounded-xl bg-white p-8 text-center text-slate-600">No events found.</p>}
        {data && <div className="mt-4 flex justify-between text-sm"><span>{data.pagination.total_records} events</span><div className="flex gap-2"><button type="button" disabled={page <= 1} onClick={() => setPage(page - 1)} className="rounded border px-3 py-2">Previous</button><button type="button" disabled={page >= data.pagination.total_pages} onClick={() => setPage(page + 1)} className="rounded border px-3 py-2">Next</button></div></div>}
      </main>
    </div>
  );
}

export default AdminEvents;
