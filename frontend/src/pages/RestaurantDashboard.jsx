import { useEffect, useMemo, useState } from "react";
import Navbar from "../components/Navbar";
import {
  createRestaurantListing,
  getPricingRecommendation,
  getRestaurantListing,
  getRestaurantListings,
  pauseRestaurantListing,
  publishRestaurantListing,
  removeRestaurantListing,
  resumeRestaurantListing,
  updateRestaurantListing,
} from "../services/api";
import { formatDateOnly, localBusinessDate } from "../utils/formatters";
import { canApplyPricingRecommendation } from "../utils/aiPresentation";

const categories = [
  ["meals", "Meals"],
  ["snacks", "Snacks"],
  ["bakery", "Bakery"],
  ["beverages", "Beverages"],
  ["desserts", "Desserts"],
  ["produce", "Produce"],
  ["other", "Other"],
];

const emptyForm = () => ({
  food_name: "",
  description: "",
  category: "meals",
  available_quantity: "1",
  regular_price: "",
  discounted_price: "",
  pickup_date: "",
  pickup_start_time: "",
  pickup_end_time: "",
  location: "",
  food_safety_information: "",
  image_url: "",
});

const formFromListing = (listing) => ({
  food_name: listing.food_name || "",
  description: listing.description || "",
  category: listing.category || "meals",
  available_quantity: String(listing.available_quantity ?? 0),
  regular_price: String(listing.regular_price ?? ""),
  discounted_price: String(listing.discounted_price ?? ""),
  pickup_date: listing.pickup_date || "",
  pickup_start_time: listing.pickup_start_time?.slice(0, 5) || "",
  pickup_end_time: listing.pickup_end_time?.slice(0, 5) || "",
  location: listing.location || "",
  food_safety_information: listing.food_safety_information || "",
  image_url: listing.image_url || "",
});

const statusLabels = {
  draft: "Draft",
  published: "Published",
  available: "Published",
  paused: "Paused",
  removed: "Removed",
  sold_out: "Sold out",
  expired: "Expired",
  cancelled: "Cancelled",
};

const isPublished = (listing) =>
  listing.status === "published" || listing.status === "available";

const formatPrice = (value) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(Number(value));

const displayName = () => {
  try {
    return JSON.parse(localStorage.getItem("user") || "null")?.full_name
      || "Restaurant Partner";
  } catch {
    return "Restaurant Partner";
  }
};

function RestaurantDashboard() {
  const [listings, setListings] = useState([]);
  const [activeFilter, setActiveFilter] = useState("all");
  const [page, setPage] = useState("listings");
  const [editingId, setEditingId] = useState(null);
  const [form, setForm] = useState(emptyForm);
  const [loading, setLoading] = useState(true);
  const [formLoading, setFormLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [actionId, setActionId] = useState(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [pricing, setPricing] = useState({});

  useEffect(() => {
    let active = true;
    getRestaurantListings()
      .then((result) => {
        if (active) setListings(result);
      })
      .catch((requestError) => {
        if (active) setError(requestError.message);
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, []);

  const visibleListings = useMemo(() => {
    if (activeFilter === "published") return listings.filter(isPublished);
    if (activeFilter === "draft") {
      return listings.filter((listing) => listing.status === "draft");
    }
    if (activeFilter === "paused") {
      return listings.filter((listing) => listing.status === "paused");
    }
    return listings.filter((listing) => listing.status !== "removed");
  }, [activeFilter, listings]);

  const publishedCount = listings.filter(isPublished).length;
  const draftCount = listings.filter((listing) => listing.status === "draft").length;
  const pausedCount = listings.filter((listing) => listing.status === "paused").length;

  const beginCreate = () => {
    setEditingId(null);
    setForm(emptyForm());
    setError("");
    setNotice("");
    setPage("form");
  };

  const beginEdit = async (listingId) => {
    setFormLoading(true);
    setError("");
    setNotice("");
    try {
      const listing = await getRestaurantListing(listingId);
      setEditingId(listing.id);
      setForm(formFromListing(listing));
      setPage("form");
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setFormLoading(false);
    }
  };

  const cancelForm = () => {
    setPage("listings");
    setEditingId(null);
    setForm(emptyForm());
    setError("");
  };

  const handleFieldChange = (event) => {
    const { name, value } = event.target;
    setForm((current) => ({ ...current, [name]: value }));
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError("");
    setNotice("");

    const regularPrice = Number(form.regular_price);
    const discountedPrice = Number(form.discounted_price);
    if (
      !Number.isFinite(regularPrice)
      || !Number.isFinite(discountedPrice)
      || regularPrice < 0
      || discountedPrice < 0
    ) {
      setError("Enter valid, non-negative prices.");
      return;
    }
    if (discountedPrice > regularPrice) {
      setError("Discounted price cannot exceed the regular price.");
      return;
    }
    if (form.pickup_end_time <= form.pickup_start_time) {
      setError("Pickup end time must be after pickup start time.");
      return;
    }
    if (form.pickup_date && form.pickup_date < localBusinessDate()) {
      setError("Pickup date cannot be earlier than today in Asia/Kolkata.");
      return;
    }

    const listingData = {
      food_name: form.food_name.trim(),
      description: form.description.trim(),
      category: form.category,
      available_quantity: Number(form.available_quantity),
      regular_price: form.regular_price,
      discounted_price: form.discounted_price,
      pickup_date: form.pickup_date || null,
      pickup_start_time: form.pickup_start_time,
      pickup_end_time: form.pickup_end_time,
      location: form.location.trim(),
      food_safety_information: form.food_safety_information.trim() || null,
      image_url: form.image_url.trim() || null,
    };

    setSaving(true);
    try {
      const savedListing = editingId
        ? await updateRestaurantListing(editingId, listingData)
        : await createRestaurantListing(listingData);
      setListings((current) => editingId
        ? current.map((item) => item.id === savedListing.id ? savedListing : item)
        : [savedListing, ...current]);
      setNotice(editingId ? "Listing changes saved." : "Draft listing created.");
      setPage("listings");
      setEditingId(null);
      setForm(emptyForm());
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setSaving(false);
    }
  };

  const handleListingAction = async (listing, action) => {
    if (["publish", "resume"].includes(action) && !listing.pickup_date) {
      await beginEdit(listing.id);
      setNotice("Add a pickup date before publishing this listing.");
      return;
    }
    if (
      action === "remove"
      && !window.confirm(`Remove "${listing.food_name}"? It will be hidden but retained for history.`)
    ) {
      return;
    }

    setActionId(listing.id);
    setError("");
    setNotice("");
    try {
      if (action === "remove") {
        await removeRestaurantListing(listing.id);
        setListings((current) => current.filter((item) => item.id !== listing.id));
        setNotice("Listing removed.");
      } else {
        const actionRequests = {
          publish: publishRestaurantListing,
          pause: pauseRestaurantListing,
          resume: resumeRestaurantListing,
        };
        const updatedListing = await actionRequests[action](listing.id);
        setListings((current) => current.map((item) =>
          item.id === updatedListing.id ? updatedListing : item,
        ));
        const messages = {
          publish: "Listing published.",
          pause: "Listing paused.",
          resume: "Listing published again.",
        };
        setNotice(messages[action]);
      }
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setActionId(null);
    }
  };

  const requestPricing = async (listing) => {
    setPricing((current) => ({ ...current, [listing.id]: { loading: true } }));
    try {
      const recommendation = await getPricingRecommendation(listing.id);
      setPricing((current) => ({ ...current, [listing.id]: { recommendation } }));
    } catch (requestError) {
      setPricing((current) => ({ ...current, [listing.id]: { error: requestError.message } }));
    }
  };

  const applySuggestedPrice = async (listing) => {
    const recommendation = pricing[listing.id]?.recommendation;
    if (!canApplyPricingRecommendation(recommendation)) return;
    if (!window.confirm(`Update the discounted price to ${formatPrice(recommendation.recommended_discounted_price)}?`)) return;
    setActionId(listing.id);
    try {
      const fullListing = await getRestaurantListing(listing.id);
      const latestRecommendation = await getPricingRecommendation(listing.id);
      if (!canApplyPricingRecommendation(latestRecommendation)) {
        setPricing((current) => ({ ...current, [listing.id]: { recommendation: latestRecommendation } }));
        setError(latestRecommendation.unavailable_reason || "A current advisory price is no longer available.");
        return;
      }
      const suggestedPrice = Number(latestRecommendation.recommended_discounted_price);
      if (suggestedPrice > Number(fullListing.discounted_price) || suggestedPrice > Number(fullListing.regular_price)) {
        setError("The listing price changed after this suggestion. Request a fresh recommendation before applying it.");
        return;
      }
      const updatedListing = await updateRestaurantListing(listing.id, {
        food_name: fullListing.food_name,
        description: fullListing.description,
        category: fullListing.category,
        available_quantity: fullListing.available_quantity,
        regular_price: fullListing.regular_price,
        discounted_price: latestRecommendation.recommended_discounted_price,
        pickup_date: fullListing.pickup_date || null,
        pickup_start_time: fullListing.pickup_start_time,
        pickup_end_time: fullListing.pickup_end_time,
        location: fullListing.location,
        food_safety_information: fullListing.food_safety_information,
        image_url: fullListing.image_url,
      });
      setListings((current) => current.map((item) => item.id === updatedListing.id ? updatedListing : item));
      setPricing((current) => ({ ...current, [listing.id]: {} }));
      setNotice("Suggested price applied. Existing bookings retain their price snapshots.");
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setActionId(null);
    }
  };

  const statusPill = (listing) => {
    const status = isPublished(listing) ? "published" : listing.status;
    const styles = {
      published: "bg-green-100 text-green-800",
      draft: "bg-slate-100 text-slate-700",
      paused: "bg-amber-100 text-amber-800",
      sold_out: "bg-slate-100 text-slate-600",
      expired: "bg-slate-100 text-slate-600",
      cancelled: "bg-slate-100 text-slate-600",
    };
    return (
      <span className={`rounded-full px-3 py-1 text-xs font-semibold ${styles[status] || styles.draft}`}>
        {statusLabels[listing.status] || listing.status}
      </span>
    );
  };

  const renderListingActions = (listing) => {
    const busy = actionId === listing.id;
    return (
      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          onClick={() => beginEdit(listing.id)}
          disabled={busy || formLoading}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
        >
          Edit
        </button>
        {listing.status === "draft" && (
          <button
            type="button"
            onClick={() => handleListingAction(listing, "publish")}
            disabled={busy}
            className="rounded-lg bg-green-600 px-3 py-2 text-sm font-semibold text-white hover:bg-green-700 disabled:opacity-50"
          >
            {busy ? "Working..." : "Publish"}
          </button>
        )}
        {isPublished(listing) && (
          <button
            type="button"
            onClick={() => handleListingAction(listing, "pause")}
            disabled={busy}
            className="rounded-lg bg-amber-500 px-3 py-2 text-sm font-semibold text-white hover:bg-amber-600 disabled:opacity-50"
          >
            {busy ? "Working..." : "Pause"}
          </button>
        )}
        {listing.status === "paused" && (
          <button
            type="button"
            onClick={() => handleListingAction(listing, "resume")}
            disabled={busy}
            className="rounded-lg bg-green-600 px-3 py-2 text-sm font-semibold text-white hover:bg-green-700 disabled:opacity-50"
          >
            {busy ? "Working..." : "Publish again"}
          </button>
        )}
        <button
          type="button"
          onClick={() => handleListingAction(listing, "remove")}
          disabled={busy}
          className="rounded-lg border border-red-200 px-3 py-2 text-sm font-medium text-red-700 hover:bg-red-50 disabled:opacity-50"
        >
          Remove
        </button>
      </div>
    );
  };

  const renderListingCard = (listing) => (
    <article key={listing.id} className="overflow-hidden rounded-2xl bg-white shadow-sm ring-1 ring-slate-200">
      {listing.image_url ? (
        <img
          src={listing.image_url}
          alt={listing.food_name}
          loading="lazy"
          className="h-48 w-full object-cover"
        />
      ) : (
        <div className="flex h-40 items-center justify-center bg-orange-50 text-5xl" aria-label="No food image">
          🍽️
        </div>
      )}
      <div className="space-y-4 p-5">
        <div className="flex items-start justify-between gap-3">
          <div>
            <h3 className="text-lg font-bold text-slate-900">{listing.food_name}</h3>
            <p className="mt-1 text-sm capitalize text-slate-500">{listing.category}</p>
          </div>
          {statusPill(listing)}
        </div>
        <div className="flex items-baseline gap-2">
          <span className="text-xl font-bold text-orange-600">
            {formatPrice(listing.discounted_price)}
          </span>
          <span className="text-sm text-slate-400 line-through">
            {formatPrice(listing.regular_price)}
          </span>
        </div>
        <dl className="grid grid-cols-2 gap-3 text-sm">
          <div>
            <dt className="text-slate-500">Pickup date</dt>
            <dd className="font-semibold text-slate-800">{formatDateOnly(listing.pickup_date)}</dd>
          </div>
          <div>
            <dt className="text-slate-500">Available</dt>
            <dd className="font-semibold text-slate-800">{listing.available_quantity} portions</dd>
          </div>
          <div>
            <dt className="text-slate-500">Pickup window</dt>
            <dd className="font-semibold text-slate-800">
              {listing.pickup_start_time?.slice(0, 5)}–{listing.pickup_end_time?.slice(0, 5)}
            </dd>
          </div>
          <div className="col-span-2">
            <dt className="text-slate-500">Location</dt>
            <dd className="font-semibold text-slate-800">{listing.location}</dd>
          </div>
        </dl>
        {isPublished(listing) && (
          <div className="space-y-2 rounded-lg bg-orange-50 p-3 text-sm">
            <button type="button" onClick={() => requestPricing(listing)} className="font-semibold text-orange-800" disabled={actionId === listing.id}>
              {pricing[listing.id]?.loading ? "Checking advisory price…" : "Get advisory price suggestion"}
            </button>
            {pricing[listing.id]?.error && <p role="alert" className="text-red-700">{pricing[listing.id].error}</p>}
            {pricing[listing.id]?.recommendation && (
              <div className="space-y-2" role="status">
                {canApplyPricingRecommendation(pricing[listing.id].recommendation) ? <>
                  <p>Current price {formatPrice(pricing[listing.id].recommendation.current_discounted_price)} · Suggested {formatPrice(pricing[listing.id].recommendation.recommended_discounted_price)}</p>
                  <p className="text-xs text-slate-600">{(pricing[listing.id].recommendation.reasons || []).join(" ") || "Rule based operational guidance; not a performance claim."}</p>
                  <button type="button" onClick={() => applySuggestedPrice(listing)} className="rounded bg-white px-3 py-1.5 font-semibold text-orange-800 ring-1 ring-orange-200">Apply suggestion…</button>
                </> : <p>No operational recommendation is available for this listing.</p>}
              </div>
            )}
          </div>
        )}
        {renderListingActions(listing)}
      </div>
    </article>
  );

  return (
    <div className="min-h-screen bg-orange-50">
      <Navbar />
      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
        <header className="flex flex-col justify-between gap-5 sm:flex-row sm:items-end">
          <div>
            <p className="text-sm font-semibold uppercase tracking-wide text-orange-600">
              Restaurant partner
            </p>
            <h1 className="mt-1 text-3xl font-bold text-slate-900">
              Welcome, {displayName()}
            </h1>
            <p className="mt-2 text-slate-600">
              Manage surplus food listings and keep your menu up to date.
            </p>
          </div>
          {page === "listings" && (
            <button
              type="button"
              onClick={beginCreate}
              className="rounded-xl bg-orange-600 px-5 py-3 font-semibold text-white shadow-sm hover:bg-orange-700"
            >
              + Create food listing
            </button>
          )}
        </header>

        {(error || notice) && (
          <div
            role={error ? "alert" : "status"}
            className={`mt-6 rounded-xl border px-4 py-3 text-sm ${
              error
                ? "border-red-200 bg-red-50 text-red-800"
                : "border-green-200 bg-green-50 text-green-800"
            }`}
          >
            {error || notice}
          </div>
        )}
        {formLoading && (
          <p className="mt-4 text-sm text-slate-600" role="status">
            Loading listing details...
          </p>
        )}

        {page === "form" ? (
          <section className="mt-8 rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200 sm:p-8">
            <div className="mb-6">
              <button
                type="button"
                onClick={cancelForm}
                className="text-sm font-semibold text-orange-700 hover:text-orange-800"
              >
                ← Back to listings
              </button>
              <h2 className="mt-4 text-2xl font-bold text-slate-900">
                {editingId ? "Edit food listing" : "Create a food listing"}
              </h2>
              <p className="mt-1 text-sm text-slate-600">
                New listings are saved as drafts. Add food safety information before publishing.
              </p>
            </div>

            <form onSubmit={handleSubmit} className="space-y-6">
              <div className="grid gap-5 md:grid-cols-2">
                <label className="space-y-2 text-sm font-medium text-slate-700">
                  Food name *
                  <input
                    name="food_name"
                    value={form.food_name}
                    onChange={handleFieldChange}
                    required
                    maxLength={150}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2.5"
                    placeholder="e.g. Vegetable biryani"
                  />
                </label>
                <label className="space-y-2 text-sm font-medium text-slate-700">
                  Category *
                  <select
                    name="category"
                    value={form.category}
                    onChange={handleFieldChange}
                    required
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2.5"
                  >
                    {!categories.some(([value]) => value === form.category) && (
                      <option value={form.category}>{form.category} (current)</option>
                    )}
                    {categories.map(([value, label]) => (
                      <option key={value} value={value}>{label}</option>
                    ))}
                  </select>
                </label>
                <label className="space-y-2 text-sm font-medium text-slate-700 md:col-span-2">
                  Description *
                  <textarea
                    name="description"
                    value={form.description}
                    onChange={handleFieldChange}
                    required
                    rows={3}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2.5"
                    placeholder="Describe the food and portion size"
                  />
                </label>
                <label className="space-y-2 text-sm font-medium text-slate-700">
                  Available quantity *
                  <input
                    name="available_quantity"
                    type="number"
                    min="0"
                    step="1"
                    value={form.available_quantity}
                    onChange={handleFieldChange}
                    required
                    className="w-full rounded-lg border border-slate-300 px-3 py-2.5"
                  />
                </label>
                <div className="grid grid-cols-2 gap-3">
                  <label className="space-y-2 text-sm font-medium text-slate-700">
                    Regular price (₹) *
                    <input
                      name="regular_price"
                      type="number"
                      min="0"
                      step="0.01"
                      value={form.regular_price}
                      onChange={handleFieldChange}
                      required
                      className="w-full rounded-lg border border-slate-300 px-3 py-2.5"
                    />
                  </label>
                  <label className="space-y-2 text-sm font-medium text-slate-700">
                    Discounted price (₹) *
                    <input
                      name="discounted_price"
                      type="number"
                      min="0"
                      step="0.01"
                      value={form.discounted_price}
                      onChange={handleFieldChange}
                      required
                      className="w-full rounded-lg border border-slate-300 px-3 py-2.5"
                    />
                  </label>
                </div>
                <label className="space-y-2 text-sm font-medium text-slate-700">
                  Pickup date (required to publish)
                  <input name="pickup_date" type="date" min={localBusinessDate()} value={form.pickup_date} onChange={handleFieldChange} className="w-full rounded-lg border border-slate-300 px-3 py-2.5" />
                  <span className="block text-xs font-normal text-slate-500">Date-only value is interpreted in Asia/Kolkata. Older drafts may have no date; add one before publishing.</span>
                </label>
                <label className="space-y-2 text-sm font-medium text-slate-700">
                  Pickup starts *
                  <input
                    name="pickup_start_time"
                    type="time"
                    value={form.pickup_start_time}
                    onChange={handleFieldChange}
                    required
                    className="w-full rounded-lg border border-slate-300 px-3 py-2.5"
                  />
                </label>
                <label className="space-y-2 text-sm font-medium text-slate-700">
                  Pickup ends *
                  <input
                    name="pickup_end_time"
                    type="time"
                    value={form.pickup_end_time}
                    onChange={handleFieldChange}
                    required
                    className="w-full rounded-lg border border-slate-300 px-3 py-2.5"
                  />
                </label>
                <label className="space-y-2 text-sm font-medium text-slate-700 md:col-span-2">
                  Restaurant location *
                  <input
                    name="location"
                    value={form.location}
                    onChange={handleFieldChange}
                    required
                    maxLength={255}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2.5"
                    placeholder="Pickup counter, building, or campus address"
                  />
                </label>
                <label className="space-y-2 text-sm font-medium text-slate-700 md:col-span-2">
                  Food safety information
                  <textarea
                    name="food_safety_information"
                    value={form.food_safety_information}
                    onChange={handleFieldChange}
                    rows={3}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2.5"
                    placeholder="Allergens, preparation time, storage, or dietary notes"
                  />
                  <span className="block text-xs font-normal text-slate-500">
                    Required before this draft can be published.
                  </span>
                </label>
                <label className="space-y-2 text-sm font-medium text-slate-700 md:col-span-2">
                  Food image URL (optional)
                  <input
                    name="image_url"
                    type="url"
                    value={form.image_url}
                    onChange={handleFieldChange}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2.5"
                    placeholder="https://example.com/food.jpg"
                  />
                  <span className="block text-xs font-normal text-slate-500">
                    Image uploads are not configured; an HTTPS or HTTP image URL can be used.
                  </span>
                </label>
              </div>

              {form.image_url && (
                <img
                  src={form.image_url}
                  alt="Food preview"
                  className="h-40 w-56 rounded-xl object-cover"
                />
              )}

              <div className="flex flex-col-reverse gap-3 border-t border-slate-100 pt-5 sm:flex-row sm:justify-end">
                <button
                  type="button"
                  onClick={cancelForm}
                  disabled={saving}
                  className="rounded-lg border border-slate-300 px-5 py-2.5 font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={saving}
                  className="rounded-lg bg-orange-600 px-5 py-2.5 font-semibold text-white hover:bg-orange-700 disabled:opacity-60"
                >
                  {saving ? "Saving..." : editingId ? "Save changes" : "Save as draft"}
                </button>
              </div>
            </form>
          </section>
        ) : (
          <>
            <section aria-label="Listing summary" className="mt-8 grid grid-cols-2 gap-4 lg:grid-cols-4">
              {[
                ["Total listings", listings.length],
                ["Published", publishedCount],
                ["Drafts", draftCount],
                ["Paused", pausedCount],
              ].map(([label, count]) => (
                <div key={label} className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
                  <p className="text-sm font-medium text-slate-500">{label}</p>
                  <p className="mt-2 text-3xl font-bold text-slate-900">{count}</p>
                </div>
              ))}
            </section>

            <section className="mt-10">
              <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
                <div>
                  <h2 className="text-2xl font-bold text-slate-900">Manage listings</h2>
                  <p className="mt-1 text-sm text-slate-600">
                    Create drafts, publish valid listings, or pause them at any time.
                  </p>
                </div>
                <div className="flex flex-wrap gap-2" aria-label="Filter listings">
                  {[
                    ["all", "All listings"],
                    ["published", "Published"],
                    ["draft", "Draft"],
                    ["paused", "Paused"],
                  ].map(([value, label]) => (
                    <button
                      key={value}
                      type="button"
                      aria-pressed={activeFilter === value}
                      onClick={() => setActiveFilter(value)}
                      className={`rounded-full px-4 py-2 text-sm font-semibold ${
                        activeFilter === value
                          ? "bg-orange-600 text-white"
                          : "bg-white text-slate-600 ring-1 ring-slate-200 hover:bg-slate-50"
                      }`}
                    >
                      {label}
                    </button>
                  ))}
                </div>
              </div>

              {loading ? (
                <div className="py-16 text-center text-slate-600" role="status">
                  Loading your listings...
                </div>
              ) : visibleListings.length === 0 ? (
                <div className="mt-6 rounded-2xl border border-dashed border-orange-200 bg-white px-6 py-14 text-center">
                  <h3 className="text-lg font-semibold text-slate-900">No listings here yet</h3>
                  <p className="mt-2 text-sm text-slate-600">
                    Create a surplus-food listing to get started.
                  </p>
                  <button
                    type="button"
                    onClick={beginCreate}
                    className="mt-5 rounded-lg bg-orange-600 px-5 py-2.5 font-semibold text-white hover:bg-orange-700"
                  >
                    Create food listing
                  </button>
                </div>
              ) : (
                <div className="mt-6 grid gap-5 sm:grid-cols-2 xl:grid-cols-3">
                  {visibleListings.map(renderListingCard)}
                </div>
              )}
            </section>
          </>
        )}
      </main>
    </div>
  );
}

export default RestaurantDashboard;
