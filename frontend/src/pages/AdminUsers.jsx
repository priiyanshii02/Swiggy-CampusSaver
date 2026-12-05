import { useEffect, useState } from "react";

import Navbar from "../components/Navbar";
import { getAdminUsers, updateAdminUserStatus } from "../services/api";

function AdminUsers() {
  const [q, setQ] = useState("");
  const [appliedQ, setAppliedQ] = useState("");
  const [role, setRole] = useState("");
  const [accountStatus, setAccountStatus] = useState("");
  const [page, setPage] = useState(1);
  const [reload, setReload] = useState(0);
  const [savingId, setSavingId] = useState(null);
  const [notice, setNotice] = useState("");

  const requestKey = JSON.stringify([appliedQ, role, accountStatus, page, reload]);
  const [request, setRequest] = useState(null);
  useEffect(() => {
    const controller = new AbortController();
    getAdminUsers({
      q: appliedQ || undefined,
      role: role || undefined,
      account_status: accountStatus || undefined,
      page,
      page_size: 10,
    }, controller.signal).then((result) => {
      if (!controller.signal.aborted) setRequest({ key: requestKey, data: result });
    }).catch((requestError) => {
      if (!controller.signal.aborted && requestError.name !== "AbortError") setRequest({ key: requestKey, error: requestError });
    });
    return () => controller.abort();
  }, [appliedQ, role, accountStatus, page, reload, requestKey]);
  const currentRequest = request?.key === requestKey ? request : null;
  const data = currentRequest?.data;
  const error = currentRequest?.error?.message || "";
  const loading = currentRequest === null;

  const submitSearch = (event) => {
    event.preventDefault();
    setPage(1);
    if (appliedQ === q && page === 1) setReload((value) => value + 1);
    else setAppliedQ(q);
  };

  const toggleStatus = async (user) => {
    if (!window.confirm(`${user.is_active ? "Deactivate" : "Activate"} ${user.full_name}?`)) return;
    setSavingId(user.id);
    setNotice("");
    try {
      await updateAdminUserStatus(user.id, !user.is_active);
      setNotice(`Account status updated for ${user.full_name}.`);
      setReload((value) => value + 1);
    } catch (requestError) {
      setNotice("");
      setRequest({ key: requestKey, error: requestError });
    } finally {
      setSavingId(null);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar />
      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
        <h1 className="text-3xl font-bold text-slate-900">User management</h1>
        <p className="mt-2 text-slate-600">Search, review and activate or deactivate registered accounts.</p>
        <form onSubmit={submitSearch} className="mt-6 flex flex-wrap gap-3 rounded-xl bg-white p-4 shadow-sm">
          <input value={q} onChange={(event) => setQ(event.target.value)} placeholder="Search name or email" className="min-w-52 flex-1 rounded-lg border border-slate-300 px-3 py-2" />
          <select value={role} onChange={(event) => setRole(event.target.value)} className="rounded-lg border border-slate-300 px-3 py-2">
            <option value="">All roles</option>
            <option value="student">Student</option>
            <option value="restaurant_partner">Restaurant partner</option>
            <option value="event_organizer">Event organizer</option>
            <option value="admin">Admin</option>
          </select>
          <select value={accountStatus} onChange={(event) => setAccountStatus(event.target.value)} className="rounded-lg border border-slate-300 px-3 py-2">
            <option value="">All statuses</option>
            <option value="active">Active</option>
            <option value="inactive">Inactive</option>
          </select>
          <button type="submit" className="rounded-lg bg-orange-600 px-4 py-2 font-semibold text-white">Search</button>
        </form>
        {error && <p role="alert" className="mt-4 rounded-xl bg-red-50 p-4 text-red-800">{error}</p>}
        {notice && <p role="status" className="mt-4 rounded-xl bg-emerald-50 p-4 text-emerald-800">{notice}</p>}
        {loading ? <p role="status" className="py-12 text-center">Loading users...</p> : (
          <>
            <div className="mt-5 overflow-x-auto rounded-xl bg-white shadow-sm">
              <table className="min-w-full divide-y divide-slate-200 text-sm">
                <thead className="bg-slate-100 text-left text-slate-600">
                  <tr><th className="px-4 py-3">User</th><th className="px-4 py-3">Role</th><th className="px-4 py-3">Partner approval</th><th className="px-4 py-3">Status</th><th className="px-4 py-3">Action</th></tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data?.items.map((user) => (
                    <tr key={user.id}>
                      <td className="px-4 py-3"><p className="font-semibold text-slate-900">{user.full_name}</p><p className="text-slate-500">{user.email}</p></td>
                      <td className="px-4 py-3 capitalize">{user.role.replaceAll("_", " ")}</td>
                      <td className="px-4 py-3">{user.restaurant_profile?.approval_status || "—"}</td>
                      <td className="px-4 py-3"><span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${user.is_active ? "bg-emerald-50 text-emerald-700" : "bg-red-50 text-red-700"}`}>{user.is_active ? "Active" : "Inactive"}</span></td>
                      <td className="px-4 py-3">
                        {user.role !== "admin" ? (
                          <button type="button" disabled={savingId === user.id} onClick={() => toggleStatus(user)} className="rounded-lg border border-slate-300 px-3 py-1.5 font-semibold text-slate-700 disabled:opacity-50">
                            {user.is_active ? "Deactivate" : "Activate"}
                          </button>
                        ) : <span className="text-slate-400">Protected</span>}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {!data?.items.length && <p className="p-8 text-center text-slate-600">No users match these filters.</p>}
            </div>
            {data && (
              <div className="mt-4 flex items-center justify-between">
                <p className="text-sm text-slate-600">{data.pagination.total_records} users</p>
                <div className="flex gap-2">
                  <button type="button" disabled={page <= 1} onClick={() => setPage(page - 1)} className="rounded-lg border px-3 py-2 disabled:opacity-40">Previous</button>
                  <button type="button" disabled={page >= data.pagination.total_pages} onClick={() => setPage(page + 1)} className="rounded-lg border px-3 py-2 disabled:opacity-40">Next</button>
                </div>
              </div>
            )}
          </>
        )}
      </main>
    </div>
  );
}

export default AdminUsers;
