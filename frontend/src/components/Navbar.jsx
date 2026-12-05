
import { useNavigate } from "react-router-dom";

function Navbar() {
  const navigate = useNavigate();
  let user = null;
  try {
    user = JSON.parse(localStorage.getItem("user") || "null");
  } catch {
    user = null;
  }

  const handleLogout = () => {
    localStorage.removeItem("access_token");
    localStorage.removeItem("user");

    navigate("/login", { replace: true });
  };

  return (
    <nav className="flex flex-wrap items-center justify-between gap-3 bg-white px-4 py-4 shadow sm:px-8 sm:py-5">
      <h1 className="text-xl font-bold text-orange-600 sm:text-2xl">
        Swiggy CampusSaver
      </h1>

      <div className="flex flex-wrap items-center gap-2 sm:gap-3">
        {user?.role === "admin" && (
          <>
            <button type="button" onClick={() => navigate("/admin-dashboard")} className="rounded-lg border border-orange-200 px-3 py-2 text-xs font-semibold text-orange-700 hover:bg-orange-50 sm:px-4 sm:text-sm">Dashboard</button>
            <button type="button" onClick={() => navigate("/admin/users")} className="rounded-lg border border-orange-200 px-3 py-2 text-xs font-semibold text-orange-700 hover:bg-orange-50 sm:px-4 sm:text-sm">Users</button>
            <button type="button" onClick={() => navigate("/admin/listings")} className="rounded-lg border border-orange-200 px-3 py-2 text-xs font-semibold text-orange-700 hover:bg-orange-50 sm:px-4 sm:text-sm">Listings</button>
            <button type="button" onClick={() => navigate("/admin/reports")} className="rounded-lg border border-orange-200 px-3 py-2 text-xs font-semibold text-orange-700 hover:bg-orange-50 sm:px-4 sm:text-sm">Reports</button>
            <button type="button" onClick={() => navigate("/admin/analytics")} className="rounded-lg border border-orange-200 px-3 py-2 text-xs font-semibold text-orange-700 hover:bg-orange-50 sm:px-4 sm:text-sm">Analytics & AI</button>
          </>
        )}
        {user?.role === "student" && (
          <>
          <button type="button" onClick={() => navigate("/student-recommendations")} className="rounded-lg border border-orange-200 px-3 py-2 text-xs font-semibold text-orange-700 hover:bg-orange-50 sm:px-4 sm:text-sm">Recommended meals</button>
          <button
            type="button"
            onClick={() => navigate("/student-orders")}
            className="rounded-lg border border-orange-200 px-3 py-2 text-xs font-semibold text-orange-700 hover:bg-orange-50 sm:px-4 sm:text-sm"
          >
            My Orders
          </button>
          </>
        )}
        {user?.role === "restaurant_partner" && (
          <>
            <button
              type="button"
              onClick={() => navigate("/restaurant-orders")}
              className="rounded-lg border border-orange-200 px-3 py-2 text-xs font-semibold text-orange-700 hover:bg-orange-50 sm:px-4 sm:text-sm"
            >
              Restaurant Orders
            </button>
            <button
              type="button"
              onClick={() => navigate("/restaurant-inventory")}
              className="rounded-lg border border-orange-200 px-3 py-2 text-xs font-semibold text-orange-700 hover:bg-orange-50 sm:px-4 sm:text-sm"
            >
              Inventory
            </button>
            <button
              type="button"
              onClick={() => navigate("/restaurant-quotations")}
              className="rounded-lg border border-orange-200 px-3 py-2 text-xs font-semibold text-orange-700 hover:bg-orange-50 sm:px-4 sm:text-sm"
            >
              Event quotations
            </button>
            <button type="button" onClick={() => navigate("/restaurant/demand")} className="rounded-lg border border-orange-200 px-3 py-2 text-xs font-semibold text-orange-700 hover:bg-orange-50 sm:px-4 sm:text-sm">Demand forecast</button>
            <button type="button" onClick={() => navigate("/restaurant/surplus")} className="rounded-lg border border-orange-200 px-3 py-2 text-xs font-semibold text-orange-700 hover:bg-orange-50 sm:px-4 sm:text-sm">Surplus prediction</button>
            <button type="button" onClick={() => navigate("/restaurant/waste")} className="rounded-lg border border-orange-200 px-3 py-2 text-xs font-semibold text-orange-700 hover:bg-orange-50 sm:px-4 sm:text-sm">Waste analytics</button>
          </>
        )}
        {user?.role === "event_organizer" && (
          <>
            <button
              type="button"
              onClick={() => navigate("/event-dashboard")}
              className="rounded-lg border border-orange-200 px-3 py-2 text-xs font-semibold text-orange-700 hover:bg-orange-50 sm:px-4 sm:text-sm"
            >
              Event dashboard
            </button>
            <button
              type="button"
              onClick={() => navigate("/events")}
              className="rounded-lg border border-orange-200 px-3 py-2 text-xs font-semibold text-orange-700 hover:bg-orange-50 sm:px-4 sm:text-sm"
            >
              My events
            </button>
          </>
        )}
        <button
          type="button"
          onClick={handleLogout}
          className="rounded-lg bg-orange-500 px-4 py-2 text-sm font-semibold text-white hover:bg-orange-600 sm:px-5"
        >
          Logout
        </button>
      </div>
    </nav>
  );
}

export default Navbar;
