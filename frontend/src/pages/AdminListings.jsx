import { useEffect, useState } from "react";

import Navbar from "../components/Navbar";
import { getAdminListings, updateAdminListingStatus } from "../services/api";

function AdminListings() {
  const [data, setData] = useState(null);
  const [q, setQ] = useState("");
  const [listingStatus, setListingStatus] = useState("");
  const [page, setPage] = useState(1);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    getAdminListings({ q: q || undefined, status: listingStatus || undefined, page, page_size: 10 }, controller.signal)
      .then(setData)
      .catch((requestError) => {
        if (requestError.name !== "AbortError") setError(requestError.message);
      });
    return () => controller.abort();
  }, [q, listingStatus, page]);

  const moderate = async (listing, status) => {
    const reason = window.prompt(`Reason for ${status === "removed" ? "removal" : "pausing"} this listing`, "");
    if (reason === null) return;
    try {
      await updateAdminListingStatus(listing.id, status, reason);
      setNotice(`Listing #${listing.id} is now ${status}.`);
      setPage(1);
      setListingStatus(status);
    } catch (requestError) {
      setError(requestError.message);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50"><Navbar />
      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
        <h1 className="text-3xl font-bold text-slate-900">Food listing management</h1>
        <div className="mt-6 flex flex-wrap gap-3 rounded-xl bg-white p-4 shadow-sm">
          <input value={q} onChange={(event) => setQ(event.target.value)} placeholder="Search food name" className="flex-1 rounded-lg border border-slate-300 px-3 py-2" />
          <select value={listingStatus} onChange={(event) => setListingStatus(event.target.value)} className="rounded-lg border border-slate-300 px-3 py-2">
            <option value="">All statuses</option>
            <option value="published">Published</option><option value="available">Available</option><option value="paused">Paused</option><option value="removed">Removed</option>
          </select>
        </div>
        {error && <p role="alert" className="mt-4 rounded-xl bg-red-50 p-4 text-red-800">{error}</p>}
        {notice && <p role="status" className="mt-4 rounded-xl bg-emerald-50 p-4 text-emerald-800">{notice}</p>}
        <div className="mt-5 overflow-x-auto rounded-xl bg-white shadow-sm">
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-100 text-left"><tr><th className="px-4 py-3">Food</th><th className="px-4 py-3">Restaurant</th><th className="px-4 py-3">Quantity</th><th className="px-4 py-3">Price</th><th className="px-4 py-3">Status</th><th className="px-4 py-3">Moderate</th></tr></thead>
            <tbody className="divide-y divide-slate-100">{data?.items.map((listing) => (
              <tr key={listing.id}><td className="px-4 py-3"><b>{listing.food_name}</b><br /><span className="text-slate-500">{listing.category}</span></td><td className="px-4 py-3">{listing.restaurant_name}</td><td className="px-4 py-3">{listing.available_quantity}</td><td className="px-4 py-3">₹{listing.discounted_price}</td><td className="px-4 py-3 capitalize">{listing.status}</td><td className="px-4 py-3 flex gap-2"><button type="button" onClick={() => moderate(listing, "paused")} className="rounded border px-2 py-1">Pause</button><button type="button" onClick={() => moderate(listing, "removed")} className="rounded border border-red-200 px-2 py-1 text-red-700">Remove</button></td></tr>
            ))}</tbody>
          </table>
          {!data?.items.length && <p className="p-8 text-center text-slate-600">No listings found.</p>}
        </div>
        {data && <div className="mt-4 flex justify-between text-sm"><span>{data.pagination.total_records} listings</span><div className="flex gap-2"><button type="button" disabled={page <= 1} onClick={() => setPage(page - 1)} className="rounded border px-3 py-2">Previous</button><button type="button" disabled={page >= data.pagination.total_pages} onClick={() => setPage(page + 1)} className="rounded border px-3 py-2">Next</button></div></div>}
      </main>
    </div>
  );
}

export default AdminListings;
