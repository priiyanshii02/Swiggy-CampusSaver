import { useState } from "react";

const formatPrice = (value) => {
  if (value === null || value === undefined) return "Unavailable";
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(Number(value));
};

const formatTime = (value) => value?.slice(0, 5) || "Not specified";

function BookingSummary({ booking }) {
  const [imageFailed, setImageFailed] = useState(false);
  const showImage = Boolean(booking.image_url) && !imageFailed;

  return (
    <article className="overflow-hidden rounded-2xl bg-white shadow-sm ring-1 ring-slate-200">
      {showImage ? (
        <img
          src={booking.image_url}
          alt={booking.food_name}
          onError={() => setImageFailed(true)}
          className="h-52 w-full object-cover"
        />
      ) : (
        <div
          className="flex h-40 items-center justify-center bg-orange-50 text-5xl"
          aria-label="Food image unavailable"
        >
          🍽️
        </div>
      )}
      <div className="space-y-5 p-5 sm:p-7">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <p className="text-sm font-semibold capitalize text-orange-700">
              {booking.category}
            </p>
            <h2 className="mt-1 text-2xl font-bold text-slate-900">
              {booking.food_name}
            </h2>
            <p className="mt-1 text-slate-600">{booking.restaurant_name}</p>
          </div>
          <span className="rounded-full bg-slate-100 px-3 py-1 text-sm font-semibold capitalize text-slate-700">
            {booking.status.replaceAll("_", " ")}
          </span>
        </div>

        <dl className="grid gap-4 border-y border-slate-100 py-5 sm:grid-cols-2">
          <div>
            <dt className="text-sm text-slate-500">Booking number</dt>
            <dd className="mt-1 font-semibold text-slate-800">#{booking.id}</dd>
          </div>
          <div>
            <dt className="text-sm text-slate-500">Booking date</dt>
            <dd className="mt-1 font-semibold text-slate-800">
              {new Date(booking.booking_date).toLocaleString()}
            </dd>
          </div>
          <div>
            <dt className="text-sm text-slate-500">Quantity</dt>
            <dd className="mt-1 font-semibold text-slate-800">
              {booking.quantity} portions
            </dd>
          </div>
          <div>
            <dt className="text-sm text-slate-500">Price per portion at booking</dt>
            <dd className="mt-1 font-semibold text-slate-800">
              {formatPrice(booking.unit_price)}
            </dd>
          </div>
          <div>
            <dt className="text-sm text-slate-500">Pickup window</dt>
            <dd className="mt-1 font-semibold text-slate-800">
              {formatTime(booking.pickup_start_time)}–{formatTime(booking.pickup_end_time)}
            </dd>
          </div>
          <div>
            <dt className="text-sm text-slate-500">Pickup location</dt>
            <dd className="mt-1 font-semibold text-slate-800">
              {booking.pickup_location}
            </dd>
          </div>
          {booking.pickup_information && (
            <div className="sm:col-span-2">
              <dt className="text-sm text-slate-500">Pickup information</dt>
              <dd className="mt-1 whitespace-pre-wrap font-semibold text-slate-800">
                {booking.pickup_information}
              </dd>
            </div>
          )}
        </dl>

        <div className="flex items-center justify-between gap-4">
          <span className="font-semibold text-slate-700">Booking total</span>
          <span className="text-2xl font-bold text-orange-600">
            {formatPrice(booking.total_amount)}
          </span>
        </div>
      </div>
    </article>
  );
}

export default BookingSummary;
