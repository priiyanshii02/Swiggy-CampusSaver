import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import Navbar from "../components/Navbar";
import StudentShell from "../components/StudentShell";
import { OrderStatusBadge, OrderStatusTracker } from "../components/OrderStatus";
import {
  cancelStudentOrder,
  getRestaurantOrder,
  getStudentOrder,
  updateRestaurantOrderStatus,
} from "../services/api";

const nextStatuses = {
  pending: ["confirmed", "Confirm order"],
  confirmed: ["ready_for_pickup", "Mark ready for pickup"],
  ready_for_pickup: ["completed", "Mark completed"],
};

const formatPrice = (value) => {
  if (value === null || value === undefined) return "Unavailable";
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(Number(value));
};

function OrderDetails({ audience }) {
  const { orderId } = useParams();
  const restaurantView = audience === "restaurant";
  const [response, setResponse] = useState(null);
  const [actionError, setActionError] = useState("");
  const [saving, setSaving] = useState(false);
  const currentResponse = response?.key === `${audience}:${orderId}`
    ? response
    : null;
  const order = currentResponse?.order || null;
  const loading = currentResponse === null;
  const error = currentResponse?.error || actionError;

  useEffect(() => {
    const controller = new AbortController();
    const fetchOrder = restaurantView ? getRestaurantOrder : getStudentOrder;
    fetchOrder(orderId, controller.signal)
      .then((result) => {
        setResponse({
          key: `${audience}:${orderId}`,
          order: result,
          error: "",
        });
      })
      .catch((requestError) => {
        if (requestError.name !== "AbortError") {
          setResponse({
            key: `${audience}:${orderId}`,
            order: null,
            error: requestError.message,
          });
        }
      });

    return () => controller.abort();
  }, [audience, orderId, restaurantView]);

  const updateOrder = async (action) => {
    if (
      action === "cancel"
      && !window.confirm("Cancel this order and release its reserved food?")
    ) {
      return;
    }

    setSaving(true);
    setActionError("");
    try {
      const updated = action === "cancel"
        ? await cancelStudentOrder(order.id)
        : await updateRestaurantOrderStatus(order.id, action);
      setResponse({
        key: `${audience}:${orderId}`,
        order: updated,
        error: "",
      });
    } catch (requestError) {
      setActionError(requestError.message);
    } finally {
      setSaving(false);
    }
  };

  const nextStatus = nextStatuses[order?.status];
  const studentCanCancel = !restaurantView
    && ["pending", "confirmed"].includes(order?.status);

  const mainContent = (
    <main className="mx-auto max-w-4xl py-2">
        <Link
          to={restaurantView ? "/restaurant-orders" : "/student-orders"}
          className="text-sm font-semibold text-orange-700 hover:text-orange-800"
        >
          ← {restaurantView ? "Restaurant Orders" : "My Orders"}
        </Link>

        {loading && (
          <p className="py-14 text-center text-slate-600" role="status">
            Loading order details...
          </p>
        )}
        {error && (
          <p
            role="alert"
            className="mt-5 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800"
          >
            {error}
          </p>
        )}
        {order && (
          <>
            <header className="mb-5 mt-5 flex flex-wrap items-start justify-between gap-3">
              <div>
                <p className="text-sm font-semibold uppercase tracking-wide text-orange-600">
                  Order #{order.id}
                </p>
                <h1 className="mt-1 text-3xl font-bold text-slate-900">
                  {order.food_name}
                </h1>
                <p className="mt-2 text-slate-600">
                  {order.restaurant_name} · {order.category}
                </p>
              </div>
              <OrderStatusBadge status={order.status} />
            </header>

            <section className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200 sm:p-7">
              <h2 className="mb-4 text-lg font-bold text-slate-900">
                Order progress
              </h2>
              <OrderStatusTracker status={order.status} />

              <dl className="mt-6 grid gap-5 border-t border-slate-100 pt-5 sm:grid-cols-2">
                {restaurantView && (
                  <div>
                    <dt className="text-sm text-slate-500">Student</dt>
                    <dd className="mt-1 font-semibold text-slate-800">
                      {order.student_name || "Student"}
                    </dd>
                  </div>
                )}
                <div>
                  <dt className="text-sm text-slate-500">Quantity</dt>
                  <dd className="mt-1 font-semibold text-slate-800">{order.quantity}</dd>
                </div>
                <div>
                  <dt className="text-sm text-slate-500">Total amount</dt>
                  <dd className="mt-1 font-semibold text-slate-800">
                    {formatPrice(order.total_amount)}
                  </dd>
                </div>
                <div>
                  <dt className="text-sm text-slate-500">Booking time</dt>
                  <dd className="mt-1 font-semibold text-slate-800">
                    {new Date(order.booking_date).toLocaleString()}
                  </dd>
                </div>
                <div>
                  <dt className="text-sm text-slate-500">Pickup window</dt>
                  <dd className="mt-1 font-semibold text-slate-800">
                    {order.pickup_start_time.slice(0, 5)}–{order.pickup_end_time.slice(0, 5)}
                  </dd>
                </div>
                <div>
                  <dt className="text-sm text-slate-500">Pickup location</dt>
                  <dd className="mt-1 font-semibold text-slate-800">
                    {order.pickup_location}
                  </dd>
                </div>
                {order.pickup_information && (
                  <div className="sm:col-span-2">
                    <dt className="text-sm text-slate-500">Pickup details</dt>
                    <dd className="mt-1 whitespace-pre-wrap font-semibold text-slate-800">
                      {order.pickup_information}
                    </dd>
                  </div>
                )}
              </dl>

              {(nextStatus || studentCanCancel) && (
                <div className="mt-6 flex flex-wrap gap-3 border-t border-slate-100 pt-5">
                  {nextStatus && restaurantView && (
                    <button
                      type="button"
                      disabled={saving}
                      onClick={() => updateOrder(nextStatus[0])}
                      className="rounded-lg bg-orange-600 px-4 py-2.5 font-semibold text-white hover:bg-orange-700 disabled:opacity-50"
                    >
                      {saving ? "Updating..." : nextStatus[1]}
                    </button>
                  )}
                  {studentCanCancel && (
                    <button
                      type="button"
                      disabled={saving}
                      onClick={() => updateOrder("cancel")}
                      className="rounded-lg border border-red-200 px-4 py-2.5 font-semibold text-red-700 hover:bg-red-50 disabled:opacity-50"
                    >
                      {saving ? "Cancelling..." : "Cancel order"}
                    </button>
                  )}
                </div>
              )}
            </section>
          </>
        )}
      </main>
  );

  if (restaurantView) {
    return (
      <div className="min-h-screen bg-orange-50">
        <Navbar />
        {mainContent}
      </div>
    );
  }

  return <StudentShell activeNav="orders">{mainContent}</StudentShell>;
}

export default OrderDetails;
