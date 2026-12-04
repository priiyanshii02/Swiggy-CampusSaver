import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import Navbar from "../components/Navbar";
import OrderCard from "../components/OrderCard";
import { getStudentOrders } from "../services/api";

const orderStatuses = [
  ["", "All orders"],
  ["pending", "Pending"],
  ["confirmed", "Confirmed"],
  ["ready_for_pickup", "Ready for pickup"],
  ["completed", "Completed"],
  ["cancelled", "Cancelled"],
  ["no_show", "No show (legacy)"],
];

function MyOrders() {
  const [statusFilter, setStatusFilter] = useState("");
  const [response, setResponse] = useState(null);
  const [reloadKey, setReloadKey] = useState(0);
  const currentResponse = response?.key === `${statusFilter}:${reloadKey}`
    ? response
    : null;
  const orders = currentResponse?.orders || null;
  const error = currentResponse?.error || "";

  useEffect(() => {
    const controller = new AbortController();
    getStudentOrders(
      { status: statusFilter, page: 1, page_size: 100 },
      controller.signal,
    )
      .then((result) => {
        setResponse({
          key: `${statusFilter}:${reloadKey}`,
          orders: result,
          error: "",
        });
      })
      .catch((requestError) => {
        if (requestError.name !== "AbortError") {
          setResponse({
            key: `${statusFilter}:${reloadKey}`,
            orders: null,
            error: requestError.message,
          });
        }
      });

    return () => controller.abort();
  }, [statusFilter, reloadKey]);

  return (
    <div className="min-h-screen bg-orange-50">
      <Navbar />
      <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8">
        <Link
          to="/student-dashboard"
          className="text-sm font-semibold text-orange-700 hover:text-orange-800"
        >
          ← Student dashboard
        </Link>
        <header className="mt-5 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <p className="text-sm font-semibold uppercase tracking-wide text-orange-600">
              Student orders
            </p>
            <h1 className="mt-1 text-3xl font-bold text-slate-900">My Orders</h1>
            <p className="mt-2 text-slate-600">
              Follow order progress and check your pickup details.
            </p>
          </div>
          <label className="space-y-2 text-sm font-medium text-slate-700">
            Filter by status
            <select
              value={statusFilter}
              onChange={(event) => setStatusFilter(event.target.value)}
              className="block min-w-48 rounded-lg border border-slate-300 bg-white px-3 py-2.5"
            >
              {orderStatuses.map(([value, label]) => (
                <option key={value || "all"} value={value}>{label}</option>
              ))}
            </select>
          </label>
        </header>

        {error && (
          <div
            role="alert"
            className="mt-6 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800"
          >
            <span>{error}</span>
            <button
              type="button"
              onClick={() => setReloadKey((current) => current + 1)}
              className="font-semibold underline"
            >
              Try again
            </button>
          </div>
        )}
        {orders === null && !error && (
          <p className="py-14 text-center text-slate-600" role="status">
            Loading your orders...
          </p>
        )}
        {orders?.length === 0 && (
          <div className="mt-6 rounded-2xl bg-white p-8 text-center shadow-sm">
            <h2 className="text-xl font-semibold text-slate-900">
              No orders found
            </h2>
            <p className="mt-2 text-slate-600">
              New food reservations and their status updates will appear here.
            </p>
            <Link
              to="/student-discovery"
              className="mt-5 inline-flex rounded-lg bg-orange-600 px-4 py-2.5 font-semibold text-white hover:bg-orange-700"
            >
              Discover food
            </Link>
          </div>
        )}
        {!!orders?.length && (
          <div className="mt-6 space-y-4">
            {orders.map((order) => (
              <OrderCard key={order.id} order={order} audience="student" />
            ))}
          </div>
        )}
      </main>
    </div>
  );
}

export default MyOrders;
