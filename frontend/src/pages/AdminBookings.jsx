import { useEffect, useState } from "react";

import Navbar from "../components/Navbar";
import { getAdminBookings } from "../services/api";

function AdminBookings() {
  const [data, setData] = useState(null);
  const [bookingStatus, setBookingStatus] = useState("");
  const [bookingId, setBookingId] = useState("");
  const [page, setPage] = useState(1);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    getAdminBookings({
      booking_id: bookingId || undefined,
      status: bookingStatus || undefined,
      page,
      page_size: 10,
    }, controller.signal)
      .then(setData)
      .catch((requestError) => {
        if (requestError.name !== "AbortError") setError(requestError.message);
      });
    return () => controller.abort();
  }, [bookingStatus, bookingId, page]);

  return (
    <div className="min-h-screen bg-slate-50"><Navbar />
      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
        <h1 className="text-3xl font-bold text-slate-900">Booking management</h1>
        <div className="mt-6 flex flex-wrap gap-3 rounded-xl bg-white p-4 shadow-sm">
          <input value={bookingId} onChange={(event) => setBookingId(event.target.value)} type="number" min="1" placeholder="Booking ID" className="rounded-lg border border-slate-300 px-3 py-2" />
          <select value={bookingStatus} onChange={(event) => setBookingStatus(event.target.value)} className="rounded-lg border border-slate-300 px-3 py-2">
            <option value="">All statuses</option><option value="pending">Pending</option><option value="confirmed">Confirmed</option><option value="ready_for_pickup">Ready for pickup</option><option value="completed">Completed</option><option value="cancelled">Cancelled</option><option value="no_show">No show</option>
          </select>
        </div>
        {error && <p role="alert" className="mt-4 rounded-xl bg-red-50 p-4 text-red-800">{error}</p>}
        <div className="mt-5 overflow-x-auto rounded-xl bg-white shadow-sm">
          <table className="min-w-full divide-y divide-slate-200 text-sm"><thead className="bg-slate-100 text-left"><tr><th className="px-4 py-3">Booking</th><th className="px-4 py-3">Student</th><th className="px-4 py-3">Food / restaurant</th><th className="px-4 py-3">Quantity</th><th className="px-4 py-3">Amount</th><th className="px-4 py-3">Status</th></tr></thead>
            <tbody className="divide-y divide-slate-100">{data?.items.map((booking) => <tr key={booking.id}><td className="px-4 py-3">#{booking.id}<br /><span className="text-slate-500">{new Date(booking.booking_date).toLocaleString()}</span></td><td className="px-4 py-3">{booking.student_name}</td><td className="px-4 py-3"><b>{booking.food_name}</b><br /><span className="text-slate-500">{booking.restaurant_name}</span></td><td className="px-4 py-3">{booking.quantity}</td><td className="px-4 py-3">₹{booking.total_amount}</td><td className="px-4 py-3 capitalize">{booking.status.replaceAll("_", " ")}</td></tr>)}</tbody>
          </table>
          {!data?.items.length && <p className="p-8 text-center text-slate-600">No bookings found.</p>}
        </div>
        {data && <div className="mt-4 flex justify-between text-sm"><span>{data.pagination.total_records} bookings</span><div className="flex gap-2"><button type="button" disabled={page <= 1} onClick={() => setPage(page - 1)} className="rounded border px-3 py-2">Previous</button><button type="button" disabled={page >= data.pagination.total_pages} onClick={() => setPage(page + 1)} className="rounded border px-3 py-2">Next</button></div></div>}
      </main>
    </div>
  );
}

export default AdminBookings;
