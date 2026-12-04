import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import BookingSummary from "../components/BookingSummary";
import Navbar from "../components/Navbar";
import { getStudentBookings } from "../services/api";

function MyBookings() {
  const [bookings, setBookings] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    getStudentBookings(controller.signal)
      .then(setBookings)
      .catch((requestError) => {
        if (requestError.name !== "AbortError") setError(requestError.message);
      });

    return () => controller.abort();
  }, []);

  return (
    <div className="min-h-screen bg-orange-50">
      <Navbar />
      <main className="mx-auto max-w-5xl px-4 py-8 sm:px-6 lg:px-8">
        <Link
          to="/student-dashboard"
          className="text-sm font-semibold text-orange-700 hover:text-orange-800"
        >
          ← Student dashboard
        </Link>
        <header className="mb-6 mt-5">
          <h1 className="text-3xl font-bold text-slate-900">My bookings</h1>
          <p className="mt-2 text-slate-600">
            Review your food reservations and pickup details.
          </p>
        </header>

        {error && (
          <p
            role="alert"
            className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800"
          >
            {error}
          </p>
        )}
        {bookings === null && !error && (
          <p className="py-12 text-center text-slate-600" role="status">
            Loading your bookings...
          </p>
        )}
        {bookings?.length === 0 && (
          <div className="rounded-2xl bg-white p-8 text-center shadow-sm">
            <h2 className="text-xl font-semibold text-slate-900">
              No bookings yet
            </h2>
            <p className="mt-2 text-slate-600">
              Browse campus food offers and your reservations will appear here.
            </p>
            <Link
              to="/student-discovery"
              className="mt-5 inline-flex rounded-lg bg-orange-600 px-4 py-2.5 font-semibold text-white hover:bg-orange-700"
            >
              Find food
            </Link>
          </div>
        )}
        {!!bookings?.length && (
          <div className="space-y-5">
            {bookings.map((booking) => (
              <div key={booking.id}>
                <BookingSummary booking={booking} />
                <Link
                  to={`/student-bookings/${booking.id}`}
                  className="mt-2 inline-flex text-sm font-semibold text-orange-700 hover:text-orange-800"
                >
                  View booking details →
                </Link>
              </div>
            ))}
          </div>
        )}
      </main>
    </div>
  );
}

export default MyBookings;
