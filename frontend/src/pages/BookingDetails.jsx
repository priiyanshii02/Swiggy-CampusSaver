import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import BookingSummary from "../components/BookingSummary";
import Navbar from "../components/Navbar";
import { cancelStudentBooking, getStudentBooking } from "../services/api";

function BookingDetails({ confirmation = false }) {
  const { bookingId } = useParams();
  const [response, setResponse] = useState(null);
  const [actionError, setActionError] = useState("");
  const [cancelling, setCancelling] = useState(false);
  const currentResponse = response?.bookingId === bookingId ? response : null;
  const booking = currentResponse?.booking || null;
  const loading = currentResponse === null;
  const error = currentResponse?.error || actionError;

  useEffect(() => {
    const controller = new AbortController();
    getStudentBooking(bookingId, controller.signal)
      .then((result) => {
        setResponse({ bookingId, booking: result, error: "" });
      })
      .catch((requestError) => {
        if (requestError.name !== "AbortError") {
          setResponse({
            bookingId,
            booking: null,
            error: requestError.message,
          });
        }
      });

    return () => controller.abort();
  }, [bookingId]);

  const cancelBooking = async () => {
    if (!window.confirm("Cancel this booking and release its reserved quantity?")) {
      return;
    }
    setCancelling(true);
    setActionError("");
    try {
      const updated = await cancelStudentBooking(booking.id);
      setResponse({ bookingId, booking: updated, error: "" });
    } catch (requestError) {
      setActionError(requestError.message);
    } finally {
      setCancelling(false);
    }
  };

  const cancellable = booking?.status === "pending"
    || booking?.status === "confirmed";

  return (
    <div className="min-h-screen bg-orange-50">
      <Navbar />
      <main className="mx-auto max-w-4xl px-4 py-8 sm:px-6 lg:px-8">
        <Link
          to="/student-bookings"
          className="text-sm font-semibold text-orange-700 hover:text-orange-800"
        >
          ← My bookings
        </Link>

        {confirmation && booking && (
          <section className="my-6 rounded-2xl border border-green-200 bg-green-50 p-5 text-green-900">
            <h1 className="text-2xl font-bold">
              {booking.status === "cancelled" ? "Booking cancelled" : "Booking confirmed"}
            </h1>
            <p className="mt-1 text-sm">
              {booking.status === "cancelled"
                ? "The reserved food quantity has been released."
                : "Your reservation is saved. Payment is not collected in this module."}
            </p>
          </section>
        )}
        {!confirmation && (
          <h1 className="mb-5 mt-5 text-3xl font-bold text-slate-900">
            Booking details
          </h1>
        )}

        {loading && (
          <p className="py-12 text-center text-slate-600" role="status">
            Loading booking details...
          </p>
        )}
        {error && (
          <p
            role="alert"
            className="mb-5 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800"
          >
            {error}
          </p>
        )}
        {booking && (
          <>
            <BookingSummary booking={booking} />
            <div className="mt-5 flex flex-wrap gap-3">
              {cancellable && (
                <button
                  type="button"
                  disabled={cancelling}
                  onClick={cancelBooking}
                  className="rounded-lg border border-red-200 px-4 py-2.5 font-semibold text-red-700 hover:bg-red-50 disabled:opacity-50"
                >
                  {cancelling ? "Cancelling..." : "Cancel booking"}
                </button>
              )}
              <Link
                to="/student-discovery"
                className="rounded-lg bg-orange-600 px-4 py-2.5 font-semibold text-white hover:bg-orange-700"
              >
                Browse more food
              </Link>
            </div>
          </>
        )}
      </main>
    </div>
  );
}

export default BookingDetails;
