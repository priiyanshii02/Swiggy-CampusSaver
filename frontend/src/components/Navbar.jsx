
import { useNavigate } from "react-router-dom";
import {
  clearSession,
  getDashboardPath,
  getStoredUser,
} from "../utils/authSession";

function Navbar() {
  const navigate = useNavigate();
  const user = getStoredUser();

  const handleLogout = () => {
    clearSession();
    navigate("/login", { replace: true });
  };

  const homePath = getDashboardPath(user?.role);

  return (
    <nav className="flex flex-wrap items-center justify-between gap-3 bg-white px-4 py-4 shadow sm:px-8 sm:py-5">
      <button
        type="button"
        onClick={() => navigate(homePath)}
        className="text-left text-xl font-bold text-orange-600 hover:text-orange-700 sm:text-2xl"
      >
        Swiggy CampusSaver
      </button>

      <div className="flex flex-wrap items-center gap-2 sm:gap-3">
        {user?.role === "admin" && (
          <>
            <button type="button" onClick={() => navigate("/admin-dashboard")} className="rounded-lg border border-orange-200 px-3 py-2 text-xs font-semibold text-orange-700 hover:bg-orange-50 sm:px-4 sm:text-sm">Dashboard</button>
            <button type="button" onClick={() => navigate("/admin/users")} className="rounded-lg border border-orange-200 px-3 py-2 text-xs font-semibold text-orange-700 hover:bg-orange-50 sm:px-4 sm:text-sm">Users</button>
            <button type="button" onClick={() => navigate("/admin/listings")} className="rounded-lg border border-orange-200 px-3 py-2 text-xs font-semibold text-orange-700 hover:bg-orange-50 sm:px-4 sm:text-sm">Listings</button>
            <button type="button" onClick={() => navigate("/admin/bookings")} className="rounded-lg border border-orange-200 px-3 py-2 text-xs font-semibold text-orange-700 hover:bg-orange-50 sm:px-4 sm:text-sm">Bookings</button>
            <button type="button" onClick={() => navigate("/admin/events")} className="rounded-lg border border-orange-200 px-3 py-2 text-xs font-semibold text-orange-700 hover:bg-orange-50 sm:px-4 sm:text-sm">Events</button>
            <button type="button" onClick={() => navigate("/admin/reports")} className="rounded-lg border border-orange-200 px-3 py-2 text-xs font-semibold text-orange-700 hover:bg-orange-50 sm:px-4 sm:text-sm">Reports</button>
            <button type="button" onClick={() => navigate("/admin/audit")} className="rounded-lg border border-orange-200 px-3 py-2 text-xs font-semibold text-orange-700 hover:bg-orange-50 sm:px-4 sm:text-sm">Audit</button>
            <button type="button" onClick={() => navigate("/admin/analytics")} className="rounded-lg border border-orange-200 px-3 py-2 text-xs font-semibold text-orange-700 hover:bg-orange-50 sm:px-4 sm:text-sm">Analytics & AI</button>
          </>
        )}
        {user?.role === "student" && (
          <>
          <button type="button" onClick={() => navigate("/student-dashboard")} className="rounded-lg border border-orange-200 px-3 py-2 text-xs font-semibold text-orange-700 hover:bg-orange-50 sm:px-4 sm:text-sm">Dashboard</button>
          <button type="button" onClick={() => navigate("/student-discovery")} className="rounded-lg border border-orange-200 px-3 py-2 text-xs font-semibold text-orange-700 hover:bg-orange-50 sm:px-4 sm:text-sm">Discover food</button>
          <button type="button" onClick={() => navigate("/student-recommendations")} className="rounded-lg border border-orange-200 px-3 py-2 text-xs font-semibold text-orange-700 hover:bg-orange-50 sm:px-4 sm:text-sm">Recommended meals</button>
          <button type="button" onClick={() => navigate("/student-bookings")} className="rounded-lg border border-orange-200 px-3 py-2 text-xs font-semibold text-orange-700 hover:bg-orange-50 sm:px-4 sm:text-sm">My bookings</button>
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
            <button type="button" onClick={() => navigate("/restaurant-dashboard")} className="rounded-lg border border-orange-200 px-3 py-2 text-xs font-semibold text-orange-700 hover:bg-orange-50 sm:px-4 sm:text-sm">Dashboard</button>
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
            <button
              type="button"
              onClick={() => navigate("/events/new")}
              className="rounded-lg border border-orange-200 px-3 py-2 text-xs font-semibold text-orange-700 hover:bg-orange-50 sm:px-4 sm:text-sm"
            >
              Create event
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
