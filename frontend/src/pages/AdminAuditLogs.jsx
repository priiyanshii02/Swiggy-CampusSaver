import { useEffect, useState } from "react";

import Navbar from "../components/Navbar";
import { getAdminAuditLogs } from "../services/api";

function AdminAuditLogs() {
  const [data, setData] = useState(null);
  const [actionType, setActionType] = useState("");
  const [page, setPage] = useState(1);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    getAdminAuditLogs({ action_type: actionType || undefined, page, page_size: 10 }, controller.signal)
      .then(setData)
      .catch((requestError) => {
        if (requestError.name !== "AbortError") setError(requestError.message);
      });
    return () => controller.abort();
  }, [actionType, page]);

  return (
    <div className="min-h-screen bg-slate-50"><Navbar />
      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
        <h1 className="text-3xl font-bold text-slate-900">Admin audit logs</h1>
        <div className="mt-6 flex gap-3 rounded-xl bg-white p-4 shadow-sm"><select value={actionType} onChange={(event) => setActionType(event.target.value)} className="rounded-lg border border-slate-300 px-3 py-2"><option value="">All actions</option><option value="account_status_changed">Account changes</option><option value="listing_moderation">Listing moderation</option><option value="report_resolution">Report resolution</option></select></div>
        {error && <p role="alert" className="mt-4 rounded-xl bg-red-50 p-4 text-red-800">{error}</p>}
        <div className="mt-5 overflow-x-auto rounded-xl bg-white shadow-sm"><table className="min-w-full divide-y divide-slate-200 text-sm"><thead className="bg-slate-100 text-left"><tr><th className="px-4 py-3">Action</th><th className="px-4 py-3">Admin</th><th className="px-4 py-3">Target</th><th className="px-4 py-3">Description</th><th className="px-4 py-3">Timestamp</th></tr></thead><tbody className="divide-y divide-slate-100">{data?.items.map((log) => <tr key={log.id}><td className="px-4 py-3 font-semibold">{log.action_type.replaceAll("_", " ")}</td><td className="px-4 py-3">{log.admin_name}</td><td className="px-4 py-3">{log.target_entity} #{log.target_entity_id || "—"}</td><td className="px-4 py-3">{log.description}</td><td className="px-4 py-3 text-slate-500">{new Date(log.created_at).toLocaleString()}</td></tr>)}</tbody></table>{!data?.items.length && <p className="p-8 text-center text-slate-600">No audit records found.</p>}</div>
        {data && <div className="mt-4 flex justify-between text-sm"><span>{data.pagination.total_records} logs</span><div className="flex gap-2"><button type="button" disabled={page <= 1} onClick={() => setPage(page - 1)} className="rounded border px-3 py-2">Previous</button><button type="button" disabled={page >= data.pagination.total_pages} onClick={() => setPage(page + 1)} className="rounded border px-3 py-2">Next</button></div></div>}
      </main>
    </div>
  );
}

export default AdminAuditLogs;
