const statusStyles = {
  draft: "bg-slate-100 text-slate-700",
  open: "bg-blue-100 text-blue-700",
  confirmed: "bg-emerald-100 text-emerald-700",
  completed: "bg-violet-100 text-violet-700",
  cancelled: "bg-red-100 text-red-700",
};

const statusLabels = {
  draft: "Draft",
  open: "Open",
  confirmed: "Confirmed",
  completed: "Completed",
  cancelled: "Cancelled",
};

function EventStatusBadge({ status }) {
  return (
    <span
      className={`inline-flex rounded-full px-3 py-1 text-xs font-semibold ${
        statusStyles[status] || statusStyles.draft
      }`}
    >
      {statusLabels[status] || status}
    </span>
  );
}

export default EventStatusBadge;
