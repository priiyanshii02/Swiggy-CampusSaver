export const formatMoney = (value) => {
  const amount = Number(value);
  return Number.isFinite(amount)
    ? new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 2 }).format(amount)
    : "Unavailable";
};

export const formatQuantity = (value) => {
  const amount = Number(value);
  return Number.isFinite(amount) ? amount.toLocaleString("en-IN", { maximumFractionDigits: 1 }) : "Unavailable";
};

export const formatRatioPercent = (value) => {
  if (value === null || value === undefined || value === "") return "Unavailable";
  const ratio = Number(value);
  return Number.isFinite(ratio) ? `${(ratio * 100).toFixed(1)}%` : "Unavailable";
};

export const formatDateOnly = (value) => {
  if (!value || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return "Date unavailable";
  return new Intl.DateTimeFormat("en-IN", { dateStyle: "medium", timeZone: "Asia/Kolkata" }).format(new Date(`${value}T00:00:00+05:30`));
};

export const localBusinessDate = () => new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Kolkata", year: "numeric", month: "2-digit", day: "2-digit" }).format(new Date());

export const pickupWindowIsValid = (pickupDate, start, end, minimumDate = localBusinessDate()) =>
  Boolean(pickupDate && pickupDate >= minimumDate && start && end && end > start);
