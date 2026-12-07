import React, { useEffect, useMemo, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { createReport, getStudentOrders } from "../services/api";
import { clearSession, getStoredUser } from "../utils/authSession";
import {
  BellIcon,
  BookingsCalendarIcon,
  ChevronDownIcon,
  HelpCircleIcon,
  HomeIcon,
  LogoutIcon,
  OrdersBoxIcon,
  PinIcon,
  SearchIcon,
  SparklesIcon,
  UtensilsIcon,
} from "./StudentIcons";
import "./StudentDashboard.css";

const NAV_ITEMS = [
  { key: "home", label: "Home", path: "/student-dashboard", Icon: HomeIcon },
  { key: "surplus", label: "Surplus Meals", path: "/student-discovery", Icon: UtensilsIcon },
  { key: "recommended", label: "Recommended", path: "/student-recommendations", Icon: SparklesIcon },
  { key: "orders", label: "My Orders", path: "/student-orders", Icon: OrdersBoxIcon },
  { key: "bookings", label: "My Bookings", path: "/student-bookings", Icon: BookingsCalendarIcon },
  { key: "help", label: "Help & Support", path: null, Icon: HelpCircleIcon },
];

const inferActiveNav = (pathname) => {
  if (pathname.startsWith("/student-discovery") || pathname.startsWith("/student-listings")) {
    return "surplus";
  }
  if (pathname.startsWith("/student-recommendations")) return "recommended";
  if (pathname.startsWith("/student-orders")) return "orders";
  if (pathname.startsWith("/student-bookings")) return "bookings";
  return "home";
};

export default function StudentShell({
  children,
  activeNav,
  campuses = [],
  selectedCampus = "all",
  onCampusChange,
  searchValue,
  onSearchChange,
  onSearchSubmit,
  activeOrders: providedOrders,
}) {
  const navigate = useNavigate();
  const location = useLocation();
  const user = useMemo(() => getStoredUser(), []);
  const firstName = user?.full_name?.trim().split(/\s+/)[0] || "Student";

  const [localSearch, setLocalSearch] = useState("");
  const [fetchedOrders, setFetchedOrders] = useState([]);
  const [openMenu, setOpenMenu] = useState(null);
  const [showHelpModal, setShowHelpModal] = useState(false);
  const [reportText, setReportText] = useState("");
  const [reportOrderId, setReportOrderId] = useState("");
  const [reportSubmitting, setReportSubmitting] = useState(false);
  const [reportFeedback, setReportFeedback] = useState({ type: "", text: "" });
  const topbarRef = useRef(null);

  const effectiveActiveNav = activeNav || inferActiveNav(location.pathname);
  const effectiveSearch = searchValue !== undefined ? searchValue : localSearch;
  const activeOrders = useMemo(() => {
    if (Array.isArray(providedOrders)) return providedOrders;
    return fetchedOrders.filter((ord) =>
      ["pending", "confirmed", "ready_for_pickup"].includes(ord.status),
    );
  }, [providedOrders, fetchedOrders]);

  useEffect(() => {
    if (Array.isArray(providedOrders)) return undefined;
    const controller = new AbortController();
    getStudentOrders({ page: 1, page_size: 20 }, controller.signal)
      .then((res) => {
        if (!controller.signal.aborted) {
          setFetchedOrders(Array.isArray(res) ? res : res?.items || []);
        }
      })
      .catch(() => {});
    return () => controller.abort();
  }, [providedOrders]);

  useEffect(() => {
    const handleOutside = (event) => {
      if (topbarRef.current && !topbarRef.current.contains(event.target)) {
        setOpenMenu(null);
      }
    };
    const handleEsc = (event) => {
      if (event.key === "Escape") {
        setOpenMenu(null);
        setShowHelpModal(false);
      }
    };
    document.addEventListener("mousedown", handleOutside);
    window.addEventListener("keydown", handleEsc);
    return () => {
      document.removeEventListener("mousedown", handleOutside);
      window.removeEventListener("keydown", handleEsc);
    };
  }, []);

  const handleLogout = () => {
    clearSession();
    navigate("/login", { replace: true });
  };

  const handleNavClick = (item) => {
    if (item.key === "help") {
      setReportFeedback({ type: "", text: "" });
      setShowHelpModal(true);
      return;
    }
    if (item.path) {
      navigate(item.path);
    }
  };

  const handleSearchInput = (value) => {
    if (onSearchChange) {
      onSearchChange(value);
    } else {
      setLocalSearch(value);
    }
  };

  const handleSearchFormSubmit = (event) => {
    event.preventDefault();
    if (onSearchSubmit) {
      onSearchSubmit(effectiveSearch);
      return;
    }
    const q = effectiveSearch.trim();
    navigate(q ? `/student-discovery?q=${encodeURIComponent(q)}` : "/student-discovery");
  };

  const handleReportSubmit = async (event) => {
    event.preventDefault();
    const cleaned = reportText.trim();
    if (!cleaned) {
      setReportFeedback({ type: "error", text: "Please describe your issue before submitting." });
      return;
    }
    setReportSubmitting(true);
    setReportFeedback({ type: "", text: "" });
    try {
      await createReport({
        description: cleaned,
        related_booking_id: reportOrderId ? Number(reportOrderId) : null,
      });
      setReportText("");
      setReportOrderId("");
      setReportFeedback({
        type: "success",
        text: "Report submitted to CampusSaver support. Thank you!",
      });
    } catch (submitError) {
      setReportFeedback({
        type: "error",
        text: submitError.message || "Could not submit your report.",
      });
    } finally {
      setReportSubmitting(false);
    }
  };

  return (
    <div className="cs-app">
      <aside className="cs-sidebar">
        <button
          type="button"
          className="cs-brand"
          onClick={() => navigate("/student-dashboard")}
        >
          <span className="cs-logo">S</span>
          <span>
            Swiggy<strong>CampusSaver</strong>
          </span>
        </button>

        <nav aria-label="Student navigation">
          {NAV_ITEMS.map((item) => {
            const { key, label, Icon } = item;
            return (
              <button
                type="button"
                key={key}
                className={effectiveActiveNav === key ? "cs-nav active" : "cs-nav"}
                onClick={() => handleNavClick(item)}
              >
                <span className="cs-nav-icon">
                  <Icon />
                </span>
                <span>{label}</span>
              </button>
            );
          })}
        </nav>

        <div className="cs-green-note">
          <span>🌱</span>
          <b>Together for a greener campus</b>
          <small>Give good food a second chance.</small>
        </div>

        <button type="button" className="cs-logout-btn" onClick={handleLogout}>
          <LogoutIcon width={16} height={16} />
          <span>Logout</span>
        </button>
      </aside>

      <main className="cs-main">
        <header className="cs-topbar" ref={topbarRef}>
          {onCampusChange ? (
            <div className="cs-menu-anchor">
              <button
                type="button"
                className="cs-campus"
                aria-expanded={openMenu === "campus"}
                onClick={() => setOpenMenu((m) => (m === "campus" ? null : "campus"))}
              >
                <PinIcon />
                <span>{selectedCampus === "all" ? "All Campuses" : selectedCampus}</span>
                <ChevronDownIcon />
              </button>
              {openMenu === "campus" && (
                <div className="cs-popover" role="menu">
                  <button
                    type="button"
                    className={selectedCampus === "all" ? "cs-popover-item active" : "cs-popover-item"}
                    onClick={() => {
                      onCampusChange("all");
                      setOpenMenu(null);
                    }}
                  >
                    <span>All Campuses</span>
                    {selectedCampus === "all" && <span>✓</span>}
                  </button>
                  {campuses.map((campus) => (
                    <button
                      type="button"
                      key={campus}
                      className={selectedCampus === campus ? "cs-popover-item active" : "cs-popover-item"}
                      onClick={() => {
                        onCampusChange(campus);
                        setOpenMenu(null);
                      }}
                    >
                      <span>{campus}</span>
                      {selectedCampus === campus && <span>✓</span>}
                    </button>
                  ))}
                </div>
              )}
            </div>
          ) : (
            <button
              type="button"
              className="cs-campus"
              onClick={() => navigate("/student-discovery")}
            >
              <PinIcon />
              <span>Browse Campus Food</span>
            </button>
          )}

          <form className="cs-search" onSubmit={handleSearchFormSubmit}>
            <span className="cs-search-icon">
              <SearchIcon />
            </span>
            <input
              value={effectiveSearch}
              onChange={(e) => handleSearchInput(e.target.value)}
              placeholder="Search meals, restaurants..."
            />
            {effectiveSearch && (
              <button
                type="button"
                onClick={() => handleSearchInput("")}
                aria-label="Clear search"
              >
                ×
              </button>
            )}
          </form>

          <div className="cs-menu-right">
            <div className="cs-menu-anchor">
              <button
                type="button"
                className="cs-bell"
                aria-label="Order notifications"
                aria-expanded={openMenu === "notifications"}
                onClick={() => setOpenMenu((m) => (m === "notifications" ? null : "notifications"))}
              >
                <BellIcon />
                {activeOrders.length > 0 && (
                  <span className="cs-badge-dot">{activeOrders.length}</span>
                )}
              </button>
              {openMenu === "notifications" && (
                <div className="cs-popover right" role="menu">
                  <div className="cs-popover-head">
                    <strong>Active order updates</strong>
                    <small>
                      {activeOrders.length
                        ? `${activeOrders.length} active pickup(s)`
                        : "No active orders"}
                    </small>
                  </div>
                  {activeOrders.length ? (
                    activeOrders.slice(0, 4).map((ord) => (
                      <button
                        type="button"
                        key={ord.id}
                        className="cs-popover-item"
                        onClick={() => {
                          setOpenMenu(null);
                          navigate(`/student-orders/${ord.id}`);
                        }}
                      >
                        <span>
                          {ord.food_name}
                          <br />
                          <small style={{ color: "#74777e" }}>{ord.restaurant_name}</small>
                        </span>
                        <span style={{ textTransform: "capitalize", fontSize: 11 }}>
                          {String(ord.status || "").replaceAll("_", " ")}
                        </span>
                      </button>
                    ))
                  ) : (
                    <div className="cs-popover-empty">
                      Reserve a meal to track pickup updates here.
                    </div>
                  )}
                </div>
              )}
            </div>

            <div className="cs-menu-anchor">
              <button
                type="button"
                className="cs-user"
                aria-expanded={openMenu === "profile"}
                onClick={() => setOpenMenu((m) => (m === "profile" ? null : "profile"))}
              >
                <b>{firstName[0].toUpperCase()}</b>
                <span>Hi, {firstName}</span>
                <ChevronDownIcon />
              </button>
              {openMenu === "profile" && (
                <div className="cs-popover right" role="menu">
                  <div className="cs-popover-head">
                    <strong>{user?.full_name || firstName}</strong>
                    <small>{user?.email || "Student account"}</small>
                  </div>
                  <button
                    type="button"
                    className="cs-popover-item"
                    onClick={() => {
                      setOpenMenu(null);
                      navigate("/student-orders");
                    }}
                  >
                    My Orders
                  </button>
                  <button
                    type="button"
                    className="cs-popover-item"
                    onClick={() => {
                      setOpenMenu(null);
                      navigate("/student-bookings");
                    }}
                  >
                    My Bookings
                  </button>
                  <button
                    type="button"
                    className="cs-popover-item"
                    onClick={() => {
                      setOpenMenu(null);
                      navigate("/student-recommendations");
                    }}
                  >
                    Recommended Meals
                  </button>
                  <button
                    type="button"
                    className="cs-popover-item danger"
                    onClick={() => {
                      setOpenMenu(null);
                      handleLogout();
                    }}
                  >
                    Logout
                  </button>
                </div>
              )}
            </div>
          </div>
        </header>

        <div className="cs-content">{children}</div>
      </main>

      {showHelpModal && (
        <div
          className="cs-dialog-backdrop"
          onClick={(e) => {
            if (e.target === e.currentTarget) setShowHelpModal(false);
          }}
        >
          <div className="cs-dialog" role="dialog" aria-modal="true" aria-labelledby="cs-help-title">
            <div className="cs-dialog-header">
              <h3 id="cs-help-title">Help & Support</h3>
              <button
                type="button"
                className="cs-dialog-close"
                aria-label="Close support dialog"
                onClick={() => setShowHelpModal(false)}
              >
                ×
              </button>
            </div>
            <p style={{ margin: 0, fontSize: 13, color: "#5f6368" }}>
              Having trouble with an order, pickup window, or food listing? Send a report directly to CampusSaver support.
            </p>
            <form onSubmit={handleReportSubmit}>
              {activeOrders.length > 0 && (
                <>
                  <label htmlFor="cs-report-order">Related active order (optional)</label>
                  <select
                    id="cs-report-order"
                    value={reportOrderId}
                    onChange={(e) => setReportOrderId(e.target.value)}
                  >
                    <option value="">General question / no specific order</option>
                    {activeOrders.map((ord) => (
                      <option key={ord.id} value={ord.id}>
                        Order #{ord.id} — {ord.food_name} ({ord.restaurant_name})
                      </option>
                    ))}
                  </select>
                </>
              )}
              <label htmlFor="cs-report-desc">Describe the issue</label>
              <textarea
                id="cs-report-desc"
                rows={4}
                value={reportText}
                onChange={(e) => setReportText(e.target.value)}
                placeholder="Tell us what happened so our campus team can help..."
                required
              />
              {reportFeedback.text && (
                <p
                  role={reportFeedback.type === "error" ? "alert" : "status"}
                  style={{
                    marginTop: 10,
                    padding: "9px 12px",
                    borderRadius: 10,
                    fontSize: 12,
                    background: reportFeedback.type === "error" ? "#fef2f2" : "#ecfdf5",
                    color: reportFeedback.type === "error" ? "#991b1b" : "#065f46",
                  }}
                >
                  {reportFeedback.text}
                </p>
              )}
              <div className="cs-dialog-actions">
                <button
                  type="button"
                  className="cs-btn-secondary"
                  onClick={() => setShowHelpModal(false)}
                >
                  Close
                </button>
                <button type="submit" className="cs-btn-primary" disabled={reportSubmitting}>
                  {reportSubmitting ? "Submitting..." : "Submit report"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
