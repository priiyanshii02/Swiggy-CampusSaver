import { useEffect, useState } from "react";

import Navbar from "../components/Navbar";
import { getAdminReports, updateAdminReportStatus } from "../services/api";

function AdminReports() {
  const [data, setData] = useState(null);
  const [reportStatus, setReportStatus] = useState("");
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState(null);
  const [notes, setNotes] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    getAdminReports({ status: reportStatus || undefined, page, page_size: 10 }, controller.signal)
      .then(setData)
      .catch((requestError) => {
        if (requestError.name !== "AbortError") setError(requestError.message);
      });
    return () => controller.abort();
  }, [reportStatus, page]);

  const resolve = async (nextStatus) => {
    if (!selected) return;
    try {
      await updateAdminReportStatus(selected.id, nextStatus, notes);
      setNotice(`Report #${selected.id} updated to ${nextStatus.replaceAll("_", " ")}.`);
      setSelected(null);
      setNotes("");
      const controller = new AbortController();
      getAdminReports({ status: reportStatus || undefined, page, page_size: 10 }, controller.signal).then(setData);
    } catch (requestError) {
      setError(requestError.message);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50"><Navbar />
      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
        <h1 className="text-3xl font-bold text-slate-900">Report management</h1>
        <div className="mt-6 flex gap-3 rounded-xl bg-white p-4 shadow-sm">
          <select value={reportStatus} onChange={(event) => setReportStatus(event.target.value)} className="rounded-lg border border-slate-300 px-3 py-2"><option value="">All statuses</option><option value="pending">Pending</option><option value="under_review">Under review</option><option value="resolved">Resolved</option><option value="rejected">Rejected</option></select>
        </div>
        {error && <p role="alert" className="mt-4 rounded-xl bg-red-50 p-4 text-red-800">{error}</p>}
        {notice && <p role="status" className="mt-4 rounded-xl bg-emerald-50 p-4 text-emerald-800">{notice}</p>}
        <div className="mt-5 grid gap-4 lg:grid-cols-2">{data?.items.map((report) => <article key={report.id} className="rounded-xl bg-white p-5 shadow-sm"><div className="flex items-start justify-between gap-3"><div><p className="text-sm text-slate-500">Report #{report.id} · by {report.reporter_name}</p><p className="mt-2 font-semibold text-slate-900">{report.description}</p></div><span className="rounded-full bg-slate-100 px-3 py-1 text-xs font-semibold capitalize">{report.status.replaceAll("_", " ")}</span></div><p className="mt-3 text-sm text-slate-600">Listing: {report.related_listing_id || "—"} · Booking: {report.related_booking_id || "—"} · User: {report.related_user_id || "—"} · Event: {report.related_event_id || "—"}</p>{report.admin_notes && <p className="mt-2 text-sm text-slate-700"><b>Resolution:</b> {report.admin_notes}</p>}<button type="button" onClick={() => { setSelected(report); setNotes(report.admin_notes || ""); }} className="mt-4 rounded-lg border border-orange-200 px-3 py-2 text-sm font-semibold text-orange-700">Review report</button></article>)}</div>
        {!data?.items.length && <p className="mt-5 rounded-xl bg-white p-8 text-center text-slate-600">No reports found.</p>}
        {selected && <div className="fixed inset-0 z-20 flex items-center justify-center bg-slate-900/40 p-4"><div className="w-full max-w-lg rounded-2xl bg-white p-6 shadow-xl"><h2 className="text-xl font-bold">Review report #{selected.id}</h2><p className="mt-2 text-sm text-slate-600">{selected.description}</p><textarea value={notes} onChange={(event) => setNotes(event.target.value)} placeholder="Admin resolution notes" className="mt-4 min-h-28 w-full rounded-lg border border-slate-300 p-3" /><div className="mt-4 flex flex-wrap justify-end gap-2"><button type="button" onClick={() => setSelected(null)} className="rounded-lg border px-3 py-2">Cancel</button><button type="button" onClick={() => resolve("under_review")} className="rounded-lg border border-orange-200 px-3 py-2 text-orange-700">Under review</button><button type="button" onClick={() => resolve("rejected")} className="rounded-lg border border-red-200 px-3 py-2 text-red-700">Reject</button><button type="button" onClick={() => resolve("resolved")} className="rounded-lg bg-emerald-700 px-3 py-2 text-white">Resolve</button></div></div></div>}
        {data && <div className="mt-4 flex justify-between text-sm"><span>{data.pagination.total_records} reports</span><div className="flex gap-2"><button type="button" disabled={page <= 1} onClick={() => setPage(page - 1)} className="rounded border px-3 py-2">Previous</button><button type="button" disabled={page >= data.pagination.total_pages} onClick={() => setPage(page + 1)} className="rounded border px-3 py-2">Next</button></div></div>}
      </main>
    </div>
  );
}

export default AdminReports;
