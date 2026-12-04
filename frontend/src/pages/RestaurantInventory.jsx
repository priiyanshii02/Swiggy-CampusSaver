import { useEffect, useState } from "react";

import Navbar from "../components/Navbar";
import {
  adjustRestaurantInventory,
  getRestaurantInventory,
  getRestaurantInventoryHistory,
} from "../services/api";

const movementLabels = {
  initial_stock: "Initial stock",
  booking_reserved: "Booking reserved",
  booking_cancelled: "Booking cancelled",
  manual_adjustment: "Manual adjustment",
};

const formatDate = (value) => new Date(value).toLocaleString();

function InventoryCard({ item, onUpdated }) {
  const [quantity, setQuantity] = useState(String(item.available_quantity));
  const [reason, setReason] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [showHistory, setShowHistory] = useState(false);
  const [history, setHistory] = useState(null);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [historyError, setHistoryError] = useState("");

  const loadHistory = async () => {
    setHistoryLoading(true);
    setHistoryError("");
    try {
      const entries = await getRestaurantInventoryHistory(
        item.listing_id,
        { page: 1, page_size: 50 },
      );
      setHistory(entries);
    } catch (requestError) {
      setHistoryError(requestError.message);
    } finally {
      setHistoryLoading(false);
    }
  };

  const toggleHistory = async () => {
    const nextVisibility = !showHistory;
    setShowHistory(nextVisibility);
    if (nextVisibility && history === null) await loadHistory();
  };

  const handleAdjustment = async (event) => {
    event.preventDefault();
    setError("");
    setNotice("");

    if (!/^\d+$/.test(quantity) || !Number.isSafeInteger(Number(quantity))) {
      setError("Enter a whole number of available items (zero or more).");
      return;
    }
    if (!reason.trim()) {
      setError("Provide a reason for the stock adjustment.");
      return;
    }
    const nextQuantity = Number(quantity);
    if (
      !window.confirm(
        `Set available stock for ${item.food_name} to ${nextQuantity}?`,
      )
    ) {
      return;
    }

    setSaving(true);
    try {
      const updated = await adjustRestaurantInventory(
        item.listing_id,
        nextQuantity,
        reason.trim(),
      );
      onUpdated(updated);
      setReason("");
      setNotice("Inventory updated.");
      if (showHistory) await loadHistory();
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setSaving(false);
    }
  };

  return (
    <article className="rounded-2xl bg-white p-5 shadow-sm">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">{item.food_name}</h2>
          <p className="mt-1 text-sm text-slate-500">
            Listing #{item.listing_id} · {item.listing_status.replaceAll("_", " ")}
          </p>
        </div>
        <span
          className={`rounded-full px-3 py-1 text-sm font-semibold ${
            item.sold_out
              ? "bg-red-100 text-red-700"
              : item.available_quantity <= 3
                ? "bg-amber-100 text-amber-800"
                : "bg-emerald-100 text-emerald-700"
          }`}
        >
          {item.sold_out ? "Sold out" : "In stock"}
        </span>
      </header>

      <dl className="mt-5 grid grid-cols-3 gap-3 text-center">
        {[
          ["Total listed", item.total_quantity],
          ["Available", item.available_quantity],
          ["Reserved", item.reserved_quantity],
        ].map(([label, value]) => (
          <div key={label} className="rounded-xl bg-slate-50 p-3">
            <dt className="text-xs font-medium text-slate-500">{label}</dt>
            <dd className="mt-1 text-xl font-bold text-slate-900">{value}</dd>
          </div>
        ))}
      </dl>

      <form onSubmit={handleAdjustment} className="mt-5 space-y-3">
        <h3 className="font-semibold text-slate-800">Adjust available stock</h3>
        <div className="grid gap-3 sm:grid-cols-[10rem_1fr_auto]">
          <label className="space-y-1 text-sm font-medium text-slate-700">
            New available quantity
            <input
              type="number"
              min="0"
              step="1"
              value={quantity}
              onChange={(event) => setQuantity(event.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2"
            />
          </label>
          <label className="space-y-1 text-sm font-medium text-slate-700">
            Reason
            <input
              value={reason}
              onChange={(event) => setReason(event.target.value)}
              maxLength={500}
              placeholder="e.g. Physical stock recount"
              className="w-full rounded-lg border border-slate-300 px-3 py-2"
            />
          </label>
          <button
            type="submit"
            disabled={saving}
            className="self-end rounded-lg bg-orange-600 px-4 py-2.5 font-semibold text-white hover:bg-orange-700 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {saving ? "Saving..." : "Update stock"}
          </button>
        </div>
        {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
        {notice && <p role="status" className="text-sm text-emerald-700">{notice}</p>}
      </form>

      <div className="mt-5 border-t border-slate-100 pt-4">
        <button
          type="button"
          onClick={toggleHistory}
          className="text-sm font-semibold text-orange-700 hover:text-orange-800"
        >
          {showHistory ? "Hide inventory history" : "View inventory history"}
        </button>
        {showHistory && (
          <div className="mt-3">
            {historyLoading && (
              <p role="status" className="text-sm text-slate-500">
                Loading inventory history...
              </p>
            )}
            {historyError && (
              <p role="alert" className="text-sm text-red-700">{historyError}</p>
            )}
            {history?.length === 0 && (
              <p className="text-sm text-slate-500">No inventory changes recorded.</p>
            )}
            {history?.length > 0 && (
              <ol className="divide-y divide-slate-100">
                {history.map((entry) => (
                  <li
                    key={entry.id}
                    className="flex flex-wrap items-center justify-between gap-2 py-3 text-sm"
                  >
                    <div>
                      <p className="font-semibold text-slate-800">
                        {movementLabels[entry.movement_type]}
                        {entry.booking_id ? ` · Order #${entry.booking_id}` : ""}
                      </p>
                      <p className="text-xs text-slate-500">
                        {entry.reason} · {formatDate(entry.created_at)}
                      </p>
                    </div>
                    <span className="font-semibold text-slate-700">
                      {entry.quantity_change > 0 ? "+" : ""}
                      {entry.quantity_change} ({entry.previous_quantity} →{" "}
                      {entry.new_quantity})
                    </span>
                  </li>
                ))}
              </ol>
            )}
          </div>
        )}
      </div>
    </article>
  );
}

function RestaurantInventory() {
  const [inventory, setInventory] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    getRestaurantInventory(controller.signal)
      .then(setInventory)
      .catch((requestError) => {
        if (requestError.name !== "AbortError") setError(requestError.message);
      });
    return () => controller.abort();
  }, []);

  const updateItem = (updated) => {
    setInventory((items) => items.map(
      (item) => item.listing_id === updated.listing_id ? updated : item,
    ));
  };

  const totalItems = inventory?.reduce((sum, item) => sum + item.total_quantity, 0) || 0;
  const availableItems = inventory?.reduce(
    (sum, item) => sum + item.available_quantity,
    0,
  ) || 0;
  const reservedItems = inventory?.reduce(
    (sum, item) => sum + item.reserved_quantity,
    0,
  ) || 0;

  return (
    <div className="min-h-screen bg-orange-50">
      <Navbar />
      <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8">
        <header>
          <p className="text-sm font-semibold uppercase tracking-wide text-orange-600">
            Restaurant partner
          </p>
          <h1 className="mt-1 text-3xl font-bold text-slate-900">
            Inventory Management
          </h1>
          <p className="mt-2 text-slate-600">
            Track available and reserved food, adjust stock, and review each movement.
          </p>
        </header>

        {error && (
          <p role="alert" className="mt-6 rounded-xl bg-red-50 p-4 text-red-800">
            {error}
          </p>
        )}
        {inventory === null && !error && (
          <p role="status" className="py-14 text-center text-slate-600">
            Loading inventory...
          </p>
        )}
        {inventory?.length === 0 && (
          <div className="mt-6 rounded-2xl bg-white p-8 text-center shadow-sm">
            <h2 className="text-xl font-semibold text-slate-900">
              No listings to track
            </h2>
            <p className="mt-2 text-slate-600">
              Create a food listing to start managing inventory.
            </p>
          </div>
        )}
        {inventory?.length > 0 && (
          <>
            <section className="mt-6 grid gap-3 sm:grid-cols-3" aria-label="Inventory totals">
              {[
                ["Total listed", totalItems],
                ["Available now", availableItems],
                ["Reserved / booked", reservedItems],
              ].map(([label, value]) => (
                <div key={label} className="rounded-xl bg-white p-4 shadow-sm">
                  <p className="text-sm text-slate-500">{label}</p>
                  <p className="mt-1 text-2xl font-bold text-slate-900">{value}</p>
                </div>
              ))}
            </section>
            <section className="mt-6 space-y-4">
              {inventory.map((item) => (
                <InventoryCard
                  key={item.listing_id}
                  item={item}
                  onUpdated={updateItem}
                />
              ))}
            </section>
          </>
        )}
      </main>
    </div>
  );
}

export default RestaurantInventory;
