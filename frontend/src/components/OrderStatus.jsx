const statuses = [
  ["pending", "Pending"],
  ["confirmed", "Confirmed"],
  ["ready_for_pickup", "Ready for pickup"],
  ["completed", "Completed"],
];

const statusStyles = {
  pending: "bg-amber-100 text-amber-800",
  confirmed: "bg-blue-100 text-blue-800",
  ready_for_pickup: "bg-purple-100 text-purple-800",
  completed: "bg-green-100 text-green-800",
  cancelled: "bg-red-100 text-red-800",
  no_show: "bg-slate-100 text-slate-700",
};

const labels = Object.fromEntries(statuses);
labels.cancelled = "Cancelled";
labels.no_show = "No show (legacy)";

function OrderStatusBadge({ status }) {
  return (
    <span
      className={`inline-flex rounded-full px-3 py-1 text-xs font-semibold ${
        statusStyles[status] || "bg-slate-100 text-slate-700"
      }`}
    >
      {labels[status] || status.replaceAll("_", " ")}
    </span>
  );
}

function OrderStatusTracker({ status }) {
  if (status === "cancelled" || status === "no_show") {
    return (
      <div className="rounded-xl bg-slate-50 p-4">
        <OrderStatusBadge status={status} />
        <p className="mt-2 text-sm text-slate-600">
          {status === "cancelled"
            ? "This order was cancelled."
            : "This is a historical no-show order."}
        </p>
      </div>
    );
  }

  const activeIndex = statuses.findIndex(([value]) => value === status);
  return (
    <ol
      aria-label="Order status tracker"
      className="grid gap-3 sm:grid-cols-4"
    >
      {statuses.map(([value, label], index) => {
        const complete = index <= activeIndex;
        return (
          <li
            key={value}
            aria-current={value === status ? "step" : undefined}
            className={`rounded-xl border p-3 text-center text-sm font-semibold ${
              complete
                ? "border-orange-200 bg-orange-50 text-orange-800"
                : "border-slate-200 bg-white text-slate-500"
            }`}
          >
            <span className="mr-2 inline-flex h-6 w-6 items-center justify-center rounded-full bg-white text-xs ring-1 ring-current">
              {index + 1}
            </span>
            {label}
          </li>
        );
      })}
    </ol>
  );
}

export { OrderStatusBadge, OrderStatusTracker };
