import { useState } from "react";
import { Link } from "react-router-dom";
import { formatDateOnly } from "../utils/formatters";

const formatPrice = (value) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(Number(value));

const discountPercent = (listing) => {
  const regularPrice = Number(listing.regular_price);
  if (!regularPrice) return 0;
  return Math.round(
    ((regularPrice - Number(listing.discounted_price)) / regularPrice) * 100,
  );
};

function FoodListingCard({ listing }) {
  const [imageFailed, setImageFailed] = useState(false);
  const hasImage = listing.image_url && !imageFailed;
  const isAvailable = listing.availability_status === "available";

  return (
    <article className="overflow-hidden rounded-2xl bg-white shadow-sm ring-1 ring-slate-200">
      {hasImage ? (
        <img
          src={listing.image_url}
          alt={listing.food_name}
          loading="lazy"
          onError={() => setImageFailed(true)}
          className="h-48 w-full object-cover"
        />
      ) : (
        <div
          className="flex h-48 items-center justify-center bg-orange-50 text-5xl"
          aria-label="Food image unavailable"
        >
          🍽️
        </div>
      )}
      <div className="space-y-4 p-5">
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <h2 className="text-lg font-bold text-slate-900">
              {listing.food_name}
            </h2>
            <p className="mt-1 text-sm capitalize text-slate-500">
              {listing.category}
            </p>
          </div>
          <span
            className={`shrink-0 rounded-full px-3 py-1 text-xs font-semibold ${
              isAvailable
                ? "bg-green-100 text-green-800"
                : "bg-slate-100 text-slate-700"
            }`}
          >
            {isAvailable ? "Available" : "Sold out"}
          </span>
        </div>

        <p className="min-h-10 text-sm text-slate-600">
          {listing.description || "No description provided."}
        </p>

        <div>
          <p className="text-sm font-semibold text-slate-800">
            {listing.restaurant_name}
          </p>
          <p className="text-xs text-slate-500">{listing.campus_location}</p>
        </div>

        <div className="flex flex-wrap items-baseline gap-2">
          <span className="text-xl font-bold text-orange-600">
            {formatPrice(listing.discounted_price)}
          </span>
          <span className="text-sm text-slate-400 line-through">
            {formatPrice(listing.regular_price)}
          </span>
          {discountPercent(listing) > 0 && (
            <span className="rounded-full bg-orange-100 px-2 py-1 text-xs font-bold text-orange-700">
              {discountPercent(listing)}% off
            </span>
          )}
        </div>

        <dl className="grid grid-cols-2 gap-3 text-sm">
          <div>
            <dt className="text-slate-500">Pickup date</dt>
            <dd className="font-semibold text-slate-800">{formatDateOnly(listing.pickup_date)}</dd>
          </div>
          <div>
            <dt className="text-slate-500">Quantity</dt>
            <dd className="font-semibold text-slate-800">
              {isAvailable ? `${listing.available_quantity} portions` : "0 available"}
            </dd>
          </div>
          <div>
            <dt className="text-slate-500">Pickup window</dt>
            <dd className="font-semibold text-slate-800">
              {listing.pickup_start_time.slice(0, 5)}–{listing.pickup_end_time.slice(0, 5)}
            </dd>
          </div>
          <div className="col-span-2">
            <dt className="text-slate-500">Pickup location</dt>
            <dd className="font-semibold text-slate-800">{listing.location}</dd>
          </div>
        </dl>

        <Link
          to={`/student-listings/${listing.id}`}
          className="inline-flex w-full items-center justify-center rounded-lg border border-orange-200 px-4 py-2.5 text-sm font-semibold text-orange-700 hover:bg-orange-50"
        >
          View details
        </Link>
      </div>
    </article>
  );
}

export default FoodListingCard;
