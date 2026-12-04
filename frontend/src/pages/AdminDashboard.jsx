
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import Navbar from "../components/Navbar";
import { getAdminDashboard } from "../services/api";

const cards = [
  ["total_users", "Total users", "/admin/users"],
  ["total_students", "Students", "/admin/users"],
  ["total_restaurant_partners", "Restaurant partners", "/admin/users"],
  ["total_event_organizers", "Event organizers", "/admin/users"],
  ["total_food_listings", "Food listings", "/admin/listings"],
  ["published_listings", "Published listings", "/admin/listings"],
  ["paused_listings", "Paused listings", "/admin/listings"],
  ["total_bookings", "Total bookings", "/admin/bookings"],
  ["pending_bookings", "Pending bookings", "/admin/bookings"],
  ["completed_bookings", "Completed bookings", "/admin/bookings"],
  ["total_campus_events", "Campus events", "/admin/events"],
  ["upcoming_events", "Upcoming events", "/admin/events"],
  ["total_quotations", "Total quotations", "/admin/reports"],
  ["pending_reports", "Pending reports", "/admin/reports"],
];

function AdminDashboard() {
  const [stats, setStats] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    getAdminDashboard(controller.signal)
      .then(setStats)
      .catch((requestError) => {
        if (requestError.name !== "AbortError") setError(requestError.message);
      });
    return () => controller.abort();
  }, []);

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar />
      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
        <header className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="text-sm font-semibold uppercase tracking-wide text-orange-600">Administration</p>
            <h1 className="mt-1 text-3xl font-bold text-slate-900">CampusSaver overview</h1>
            <p className="mt-2 text-slate-600">Live platform statistics and administrative tools.</p>
          </div>
          <Link to="/admin/audit" className="rounded-lg border border-slate-300 bg-white px-4 py-2.5 font-semibold text-slate-700 shadow-sm">
            View audit logs
          </Link>
        </header>
        {error && <p role="alert" className="mt-5 rounded-xl bg-red-50 p-4 text-red-800">{error}</p>}
        {!stats && !error && <p role="status" className="py-12 text-center text-slate-600">Loading platform statistics...</p>}
        {stats && (
          <section className="mt-7 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {cards.map(([key, label, route]) => (
              <Link key={key} to={route} className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm hover:border-orange-300">
                <p className="text-sm font-medium text-slate-500">{label}</p>
                <p className="mt-2 text-3xl font-bold text-slate-900">{stats[key].toLocaleString()}</p>
              </Link>
            ))}
          </section>
        )}
      </main>
    </div>
  );
}

export default AdminDashboard;
