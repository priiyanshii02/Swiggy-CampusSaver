import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import Navbar from "../components/Navbar";
import { formatDateOnly } from "../utils/formatters";
import { createStudentBooking, getStudentListing } from "../services/api";

const formatPrice = (value) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(Number(value));

function FoodDetails() {
  const { listingId } = useParams();
  const navigate = useNavigate();
  const [listingResponse, setListingResponse] = useState(null);
  const [failedImageUrl, setFailedImageUrl] = useState("");
  const [quantity, setQuantity] = useState("1");
  const [pickupInformation, setPickupInformation] = useState("");
  const [bookingError, setBookingError] = useState("");
  const [bookingInProgress, setBookingInProgress] = useState(false);
  const currentResponse = listingResponse?.listingId === listingId
    ? listingResponse
    : null;
  const listing = currentResponse?.listing || null;
  const loading = currentResponse === null;
  const error = currentResponse?.error || "";

  useEffect(() => {
    const controller = new AbortController();
    getStudentListing(listingId, controller.signal)
      .then((response) => {
        setListingResponse({ listingId, listing: response, error: "" });
      })
      .catch((requestError) => {
        if (requestError.name !== "AbortError") {
          setListingResponse({
            listingId,
            listing: null,
            error: requestError.message,
          });
        }
      });

    return () => controller.abort();
  }, [listingId]);

  const discount = listing && Number(listing.regular_price) > 0
    ? Math.round(
      ((Number(listing.regular_price) - Number(listing.discounted_price))
        / Number(listing.regular_price)) * 100,
    )
    : 0;
  const showImage = listing?.image_url && failedImageUrl !== listing.image_url;
  const selectedQuantity = Number(quantity);
  const validQuantity = Number.isInteger(selectedQuantity)
    && selectedQuantity > 0
    && selectedQuantity <= (listing?.available_quantity || 0);
  const pricedQuantity = Number.isInteger(selectedQuantity)
    && selectedQuantity > 0
    ? selectedQuantity
    : 0;
  const originalTotal = listing
    ? Number(listing.regular_price) * pricedQuantity
    : 0;
  const discountedTotal = listing
    ? Number(listing.discounted_price) * pricedQuantity
    : 0;
  const totalSavings = originalTotal - discountedTotal;

  const handleBooking = async (event) => {
    event.preventDefault();
    setBookingError("");
    if (!listing || !validQuantity) {
      setBookingError("Select a quantity within the available stock.");
      return;
    }

    setBookingInProgress(true);
    try {
      const booking = await createStudentBooking({
        listing_id: listing.id,
        quantity: selectedQuantity,
        pickup_information: pickupInformation.trim() || null,
      });
      navigate(`/student-bookings/${booking.id}/confirmation`, {
        replace: true,
      });
    } catch (requestError) {
      setBookingError(requestError.message);
    } finally {
      setBookingInProgress(false);
    }
  };

  return (
    <div className="min-h-screen bg-orange-50">
      <Navbar />
      <main className="mx-auto max-w-5xl px-4 py-8 sm:px-6 lg:px-8">
        <Link
          to="/student-discovery"
          className="text-sm font-semibold text-orange-700 hover:text-orange-800"
        >
          ← Back to food discovery
        </Link>

        {loading && (
          <p className="py-16 text-center text-slate-600" role="status">
            Loading food details...
          </p>
        )}

        {error && (
          <div
            role="alert"
            className="mt-6 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800"
          >
            {error}
          </div>
        )}

        {!loading && listing && (
          <article className="mt-6 overflow-hidden rounded-2xl bg-white shadow-sm ring-1 ring-slate-200">
            {showImage ? (
              <img
                src={listing.image_url}
                alt={listing.food_name}
                onError={() => setFailedImageUrl(listing.image_url)}
                className="h-64 w-full object-cover sm:h-96"
              />
            ) : (
              <div
                className="flex h-64 items-center justify-center bg-orange-50 text-6xl sm:h-96"
                aria-label="Food image unavailable"
              >
                🍽️
              </div>
            )}
            <div className="space-y-6 p-5 sm:p-8">
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div>
                  <p className="text-sm font-semibold capitalize text-orange-700">
                    {listing.category}
                  </p>
                  <h1 className="mt-1 text-3xl font-bold text-slate-900">
                    {listing.food_name}
                  </h1>
                  <p className="mt-2 text-slate-600">
                    {listing.restaurant_name} · {listing.campus_location}
                  </p>
                </div>
                <span
                  className={`rounded-full px-3 py-1 text-sm font-semibold ${
                    listing.availability_status === "available"
                      ? "bg-green-100 text-green-800"
                      : "bg-slate-100 text-slate-700"
                  }`}
                >
                  {listing.availability_status === "available" ? "Available" : "Sold out"}
                </span>
              </div>

              <p className="leading-7 text-slate-700">
                {listing.description || "No description provided."}
              </p>

              <div className="flex flex-wrap items-baseline gap-3">
                <span className="text-2xl font-bold text-orange-600">
                  {formatPrice(listing.discounted_price)}
                </span>
                <span className="text-slate-400 line-through">
                  {formatPrice(listing.regular_price)}
                </span>
                {discount > 0 && (
                  <span className="rounded-full bg-orange-100 px-3 py-1 text-sm font-bold text-orange-700">
                    Save {discount}%
                  </span>
                )}
              </div>

              <dl className="grid gap-5 border-y border-slate-100 py-5 sm:grid-cols-2">
                <div>
                  <dt className="text-sm text-slate-500">Pickup date</dt>
                  <dd className="mt-1 font-semibold text-slate-800">{formatDateOnly(listing.pickup_date)}</dd>
                </div>
                <div>
                  <dt className="text-sm text-slate-500">Quantity</dt>
                  <dd className="mt-1 font-semibold text-slate-800">
                    {listing.availability_status === "available"
                      ? `${listing.available_quantity} portions available`
                      : "No portions currently available"}
                  </dd>
                </div>
                <div>
                  <dt className="text-sm text-slate-500">Pickup window</dt>
                  <dd className="mt-1 font-semibold text-slate-800">
                    {listing.pickup_start_time.slice(0, 5)}–{listing.pickup_end_time.slice(0, 5)}
                  </dd>
                </div>
                <div>
                  <dt className="text-sm text-slate-500">Pickup location</dt>
                  <dd className="mt-1 font-semibold text-slate-800">
                    {listing.location}
                  </dd>
                </div>
                <div>
                  <dt className="text-sm text-slate-500">Food safety information</dt>
                  <dd className="mt-1 whitespace-pre-wrap font-semibold text-slate-800">
                    {listing.food_safety_information || "No additional safety details provided."}
                  </dd>
                </div>
              </dl>

              {bookingError && (
                <p
                  role="alert"
                  className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800"
                >
                  {bookingError}
                </p>
              )}

              <form onSubmit={handleBooking} className="space-y-5">
                <label className="block max-w-xs space-y-2 text-sm font-medium text-slate-700">
                  Quantity
                  <input
                    type="number"
                    min="1"
                    max={listing.available_quantity}
                    step="1"
                    value={quantity}
                    disabled={listing.availability_status !== "available" || bookingInProgress}
                    onChange={(event) => setQuantity(event.target.value)}
                    required
                    className="w-full rounded-lg border border-slate-300 px-3 py-2.5"
                  />
                  <span className="block text-xs font-normal text-slate-500">
                    Up to {listing.available_quantity} portions available.
                  </span>
                </label>

                <label className="block space-y-2 text-sm font-medium text-slate-700">
                  Pickup information (optional)
                  <textarea
                    value={pickupInformation}
                    onChange={(event) => setPickupInformation(event.target.value)}
                    maxLength={1000}
                    rows={2}
                    disabled={bookingInProgress}
                    placeholder="Add a note for the restaurant"
                    className="w-full rounded-lg border border-slate-300 px-3 py-2.5"
                  />
                </label>

                <dl className="space-y-3 rounded-xl bg-orange-50 p-4 text-sm">
                  <div className="flex justify-between gap-4">
                    <dt className="text-slate-600">Original total</dt>
                    <dd className="font-semibold text-slate-800">
                      {formatPrice(originalTotal)}
                    </dd>
                  </div>
                  <div className="flex justify-between gap-4">
                    <dt className="text-slate-600">Discounted total</dt>
                    <dd className="font-semibold text-slate-800">
                      {formatPrice(discountedTotal)}
                    </dd>
                  </div>
                  <div className="flex justify-between gap-4">
                    <dt className="text-slate-600">Total savings</dt>
                    <dd className="font-semibold text-green-700">
                      {formatPrice(totalSavings)}
                    </dd>
                  </div>
                  <div className="flex justify-between gap-4 border-t border-orange-200 pt-3">
                    <dt className="font-bold text-slate-900">Final payable amount</dt>
                    <dd className="text-lg font-bold text-orange-700">
                      {formatPrice(discountedTotal)}
                    </dd>
                  </div>
                </dl>
                <p className="text-xs text-slate-500">
                  No payment is collected here. Payment options are not part of this module.
                </p>
                <button
                  type="submit"
                  disabled={
                    listing.availability_status !== "available"
                    || !validQuantity
                    || bookingInProgress
                  }
                  className="w-full rounded-xl bg-orange-600 px-5 py-3 font-semibold text-white hover:bg-orange-700 disabled:cursor-not-allowed disabled:opacity-50 sm:w-auto"
                >
                  {bookingInProgress ? "Confirming booking..." : "Confirm booking"}
                </button>
              </form>
            </div>
          </article>
        )}
      </main>
    </div>
  );
}

export default FoodDetails;
