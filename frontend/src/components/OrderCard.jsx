import { Link } from "react-router-dom";

import { OrderStatusBadge } from "./OrderStatus";

const formatPrice = (value) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(Number(value));

function OrderCard({ order, audience }) {
  const restaurantView = audience === "restaurant";
  const href = restaurantView
    ? `/restaurant-orders/${order.id}`
    : `/student-orders/${order.id}`;

  return (
    <article className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-sm font-semibold text-slate-500">
            Order #{order.id}
          </p>
          <h2 className="mt-1 text-xl font-bold text-slate-900">
            {order.food_name}
          </h2>
          <p className="mt-1 text-sm text-slate-600">
            {restaurantView ? `Student: ${order.student_name || "Student"}` : order.restaurant_name}
          </p>
        </div>
        <OrderStatusBadge status={order.status} />
      </div>

      <dl className="mt-5 grid gap-4 border-y border-slate-100 py-4 sm:grid-cols-2 lg:grid-cols-4">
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
          <dt className="text-sm text-slate-500">Order time</dt>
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
      </dl>

      <Link
        to={href}
        className="mt-4 inline-flex text-sm font-semibold text-orange-700 hover:text-orange-800"
      >
        View order details →
      </Link>
    </article>
  );
}

export default OrderCard;
