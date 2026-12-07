import { studentRegistrationPayload } from "../utils/registrationValidation";
import { clearSession } from "../utils/authSession";

const API_BASE_URL = (
  import.meta.env.VITE_API_URL || "http://localhost:8000"
).replace(/\/+$/, "");

const LISTINGS_URL = `${API_BASE_URL}/api/restaurant/listings`;
const STUDENT_LISTINGS_URL = `${API_BASE_URL}/api/student/listings`;
const STUDENT_BOOKINGS_URL = `${API_BASE_URL}/api/student/bookings`;
const STUDENT_ORDERS_URL = `${API_BASE_URL}/api/student/orders`;
const RESTAURANT_ORDERS_URL = `${API_BASE_URL}/api/restaurant/orders`;
const RESTAURANT_INVENTORY_URL = `${API_BASE_URL}/api/restaurant/inventory`;
const EVENTS_URL = `${API_BASE_URL}/api/events`;
const QUOTATIONS_URL = `${API_BASE_URL}/api/quotations`;
const QUOTATION_REQUESTS_URL = `${API_BASE_URL}/api/quotation-requests`;
const RESTAURANT_QUOTATION_REQUESTS_URL =
  `${API_BASE_URL}/api/restaurant/quotation-requests`;
const RESTAURANT_QUOTATIONS_URL = `${API_BASE_URL}/api/restaurant/quotations`;
const EVENT_ORDERS_URL = `${API_BASE_URL}/api/event-orders`;

const getErrorMessage = (payload, fallback) => {
  const detail = payload?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((item) => {
        const location = Array.isArray(item.loc) ? item.loc.slice(1).join(".") : "";
        return location ? `${location}: ${item.msg}` : item.msg;
      })
      .join("; ");
  }
  if (detail && typeof detail === "object" && detail.message) {
    const fields = Array.isArray(detail.fields) ? detail.fields.join(", ") : "";
    return fields ? `${detail.message}: ${fields}` : detail.message;
  }
  return fallback;
};

const request = async (url, options = {}, authenticated = true) => {
  const headers = new Headers(options.headers || {});
  if (options.body !== undefined) {
    headers.set("Content-Type", "application/json");
  }

  if (authenticated) {
    const token = localStorage.getItem("access_token");
    if (!token) throw new Error("Please log in to continue.");
    headers.set("Authorization", `Bearer ${token}`);
  }

  let response;
  try {
    response = await fetch(url, { ...options, headers });
  } catch (error) {
    if (error.name === "AbortError") throw error;
    const networkError = new Error("Could not reach CampusSaver. Check your connection and try again.");
    networkError.kind = "network";
    throw networkError;
  }
  if (response.status === 204) return null;

  const contentType = response.headers.get("content-type") || "";
  const payload = contentType.includes("application/json")
    ? await response.json()
    : null;

  if (!response.ok) {
    if (response.status === 401 && authenticated) {
      clearSession();
      if (
        typeof window !== "undefined" &&
        window.location &&
        !["/login", "/register"].includes(window.location.pathname)
      ) {
        window.location.assign("/login?expired=1");
      }
    }
    const fallback =
      response.status === 401 && authenticated
        ? "Your session expired. Please log in again."
        : `Request failed (${response.status}). Please try again.`;
    const error = new Error(getErrorMessage(payload, fallback));
    error.status = response.status;
    error.kind = response.status === 401 ? "authentication"
      : response.status === 403 ? "authorization"
        : response.status === 404 ? "not_found"
          : response.status === 422 ? "validation"
            : response.status === 503 ? "unavailable" : "request";
    throw error;
  }

  return payload;
};

export const checkBackendHealth = async () => {
  const response = await fetch(`${API_BASE_URL}/health`);

  if (!response.ok) {
    throw new Error("Backend connection failed");
  }

  return await response.json();
};

export const loginUser = async (email, password) => {
  return request(
    `${API_BASE_URL}/auth/login`,
    {
      method: "POST",
      body: JSON.stringify({
        email,
        password,
      }),
    },
    false,
  );
};

export const registerUser = async ({ full_name, email, phone, password }) =>
  request(
    `${API_BASE_URL}/auth/register`,
    {
      method: "POST",
      body: JSON.stringify(studentRegistrationPayload({ full_name, email, phone, password })),
    },
    false,
  );

export const getRestaurantListings = (listingStatus = "all") =>
  request(
    `${LISTINGS_URL}?listing_status=${encodeURIComponent(listingStatus)}`,
  );

export const getMyRestaurantProfile = (signal) =>
  request(`${API_BASE_URL}/api/restaurant/profile`, { signal });

export const getRestaurantListing = (listingId) =>
  request(`${LISTINGS_URL}/${encodeURIComponent(listingId)}`);

export const createRestaurantListing = (listing) =>
  request(LISTINGS_URL, {
    method: "POST",
    body: JSON.stringify(listing),
  });

export const updateRestaurantListing = (listingId, listing) =>
  request(`${LISTINGS_URL}/${encodeURIComponent(listingId)}`, {
    method: "PUT",
    body: JSON.stringify(listing),
  });

export const publishRestaurantListing = (listingId) =>
  request(`${LISTINGS_URL}/${encodeURIComponent(listingId)}/publish`, {
    method: "PATCH",
  });

export const pauseRestaurantListing = (listingId) =>
  request(`${LISTINGS_URL}/${encodeURIComponent(listingId)}/pause`, {
    method: "PATCH",
  });

export const resumeRestaurantListing = (listingId) =>
  request(`${LISTINGS_URL}/${encodeURIComponent(listingId)}/resume`, {
    method: "PATCH",
  });

export const removeRestaurantListing = (listingId) =>
  request(`${LISTINGS_URL}/${encodeURIComponent(listingId)}`, {
    method: "DELETE",
  });

export const getStudentListings = (filters = {}, signal) => {
  const searchParams = new URLSearchParams();
  Object.entries(filters).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") {
      searchParams.set(key, String(value));
    }
  });
  const query = searchParams.toString();
  const url = query
    ? `${STUDENT_LISTINGS_URL}?${query}`
    : STUDENT_LISTINGS_URL;
  return request(url, { signal });
};

export const getStudentListing = (listingId, signal) =>
  request(
    `${STUDENT_LISTINGS_URL}/${encodeURIComponent(listingId)}`,
    { signal },
  );

export const getStudentCategories = (signal) =>
  request(`${API_BASE_URL}/api/student/categories`, { signal });

export const createStudentBooking = (booking) =>
  request(STUDENT_BOOKINGS_URL, {
    method: "POST",
    body: JSON.stringify(booking),
  });

export const getStudentBookings = (signal) =>
  request(STUDENT_BOOKINGS_URL, { signal });

export const getStudentBooking = (bookingId, signal) =>
  request(
    `${STUDENT_BOOKINGS_URL}/${encodeURIComponent(bookingId)}`,
    { signal },
  );

export const cancelStudentBooking = (bookingId) =>
  request(`${STUDENT_BOOKINGS_URL}/${encodeURIComponent(bookingId)}/cancel`, {
    method: "POST",
  });

const queryString = (filters = {}) => {
  const searchParams = new URLSearchParams();
  Object.entries(filters).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") {
      searchParams.set(key, String(value));
    }
  });
  const query = searchParams.toString();
  return query ? `?${query}` : "";
};

export const getStudentOrders = (filters = {}, signal) =>
  request(`${STUDENT_ORDERS_URL}${queryString(filters)}`, { signal });

export const getStudentOrder = (orderId, signal) =>
  request(
    `${STUDENT_ORDERS_URL}/${encodeURIComponent(orderId)}`,
    { signal },
  );

export const cancelStudentOrder = (orderId) =>
  request(`${STUDENT_ORDERS_URL}/${encodeURIComponent(orderId)}/cancel`, {
    method: "PATCH",
  });

export const getRestaurantOrders = (filters = {}, signal) =>
  request(`${RESTAURANT_ORDERS_URL}${queryString(filters)}`, { signal });

export const getRestaurantOrder = (orderId, signal) =>
  request(
    `${RESTAURANT_ORDERS_URL}/${encodeURIComponent(orderId)}`,
    { signal },
  );

export const updateRestaurantOrderStatus = (orderId, status) =>
  request(`${RESTAURANT_ORDERS_URL}/${encodeURIComponent(orderId)}/status`, {
    method: "PATCH",
    body: JSON.stringify({ status }),
  });

export const getRestaurantInventory = (signal) =>
  request(RESTAURANT_INVENTORY_URL, { signal });

export const getRestaurantInventoryItem = (listingId, signal) =>
  request(
    `${RESTAURANT_INVENTORY_URL}/${encodeURIComponent(listingId)}`,
    { signal },
  );

export const adjustRestaurantInventory = (
  listingId,
  availableQuantity,
  reason,
) =>
  request(`${RESTAURANT_INVENTORY_URL}/${encodeURIComponent(listingId)}`, {
    method: "PATCH",
    body: JSON.stringify({
      available_quantity: availableQuantity,
      reason,
    }),
  });

export const getRestaurantInventoryHistory = (
  listingId,
  filters = {},
  signal,
) =>
  request(
    `${RESTAURANT_INVENTORY_URL}/${encodeURIComponent(listingId)}/history${queryString(filters)}`,
    { signal },
  );

export const getEvents = (filters = {}, signal) =>
  request(`${EVENTS_URL}${queryString(filters)}`, { signal });

export const getEvent = (eventId, signal) =>
  request(`${EVENTS_URL}/${encodeURIComponent(eventId)}`, { signal });

export const createEvent = (event) =>
  request(EVENTS_URL, {
    method: "POST",
    body: JSON.stringify(event),
  });

export const updateEvent = (eventId, event) =>
  request(`${EVENTS_URL}/${encodeURIComponent(eventId)}`, {
    method: "PUT",
    body: JSON.stringify(event),
  });

export const updateEventStatus = (eventId, status) =>
  request(`${EVENTS_URL}/${encodeURIComponent(eventId)}/status`, {
    method: "PATCH",
    body: JSON.stringify({ status }),
  });

export const cancelEvent = (eventId) =>
  request(`${EVENTS_URL}/${encodeURIComponent(eventId)}`, {
    method: "DELETE",
  });

export const getRestaurantDirectory = (signal) =>
  request(`${API_BASE_URL}/api/restaurant/directory`, { signal });

export const createQuotationRequests = (eventId, data) =>
  request(
    `${EVENTS_URL}/${encodeURIComponent(eventId)}/quotation-requests`,
    {
      method: "POST",
      body: JSON.stringify(data),
    },
  );

export const getEventQuotations = (eventId, signal) =>
  request(
    `${EVENTS_URL}/${encodeURIComponent(eventId)}/quotations`,
    { signal },
  );

export const getRestaurantQuotationRequests = (filters = {}, signal) =>
  request(
    `${RESTAURANT_QUOTATION_REQUESTS_URL}${queryString(filters)}`,
    { signal },
  );

export const submitQuotation = (requestId, quotation) =>
  request(
    `${QUOTATION_REQUESTS_URL}/${encodeURIComponent(requestId)}/quotations`,
    {
      method: "POST",
      body: JSON.stringify(quotation),
    },
  );

export const getRestaurantQuotations = (filters = {}, signal) =>
  request(`${RESTAURANT_QUOTATIONS_URL}${queryString(filters)}`, { signal });

export const getQuotation = (quotationId, signal) =>
  request(`${QUOTATIONS_URL}/${encodeURIComponent(quotationId)}`, { signal });

export const updateQuotationStatus = (quotationId, status) =>
  request(`${QUOTATIONS_URL}/${encodeURIComponent(quotationId)}/status`, {
    method: "PATCH",
    body: JSON.stringify({ status }),
  });

export const acceptQuotation = (quotationId) =>
  request(`${QUOTATIONS_URL}/${encodeURIComponent(quotationId)}/accept`, {
    method: "POST",
  });

export const getEventOrder = (eventId, signal) =>
  request(
    `${EVENTS_URL}/${encodeURIComponent(eventId)}/order`,
    { signal },
  );

export const getRestaurantEventOrders = (signal) =>
  request(`${API_BASE_URL}/api/restaurant/event-orders`, { signal });

export const getEventOrderDetails = (orderId, signal) =>
  request(`${EVENT_ORDERS_URL}/${encodeURIComponent(orderId)}`, { signal });

export const updateEventOrderStatus = (orderId, status) =>
  request(`${EVENT_ORDERS_URL}/${encodeURIComponent(orderId)}/status`, {
    method: "PATCH",
    body: JSON.stringify({ status }),
  });

const ADMIN_URL = `${API_BASE_URL}/api/admin`;

export const getAdminDashboard = (signal) =>
  request(`${ADMIN_URL}/dashboard`, { signal });

export const getAdminUsers = (filters = {}, signal) =>
  request(`${ADMIN_URL}/users${queryString(filters)}`, { signal });

export const getAdminUser = (userId, signal) =>
  request(`${ADMIN_URL}/users/${encodeURIComponent(userId)}`, { signal });

export const updateAdminUserStatus = (userId, isActive) =>
  request(`${ADMIN_URL}/users/${encodeURIComponent(userId)}/status`, {
    method: "PATCH",
    body: JSON.stringify({ is_active: isActive }),
  });

export const getAdminListings = (filters = {}, signal) =>
  request(`${ADMIN_URL}/listings${queryString(filters)}`, { signal });

export const getAdminListing = (listingId, signal) =>
  request(`${ADMIN_URL}/listings/${encodeURIComponent(listingId)}`, { signal });

export const updateAdminListingStatus = (listingId, status, reason) =>
  request(`${ADMIN_URL}/listings/${encodeURIComponent(listingId)}/status`, {
    method: "PATCH",
    body: JSON.stringify({ status, reason }),
  });

export const getAdminBookings = (filters = {}, signal) =>
  request(`${ADMIN_URL}/bookings${queryString(filters)}`, { signal });

export const getAdminBooking = (bookingId, signal) =>
  request(`${ADMIN_URL}/bookings/${encodeURIComponent(bookingId)}`, { signal });

export const getAdminEvents = (filters = {}, signal) =>
  request(`${ADMIN_URL}/events${queryString(filters)}`, { signal });

export const getAdminEvent = (eventId, signal) =>
  request(`${ADMIN_URL}/events/${encodeURIComponent(eventId)}`, { signal });

export const getAdminReports = (filters = {}, signal) =>
  request(`${ADMIN_URL}/reports${queryString(filters)}`, { signal });

export const getAdminReport = (reportId, signal) =>
  request(`${ADMIN_URL}/reports/${encodeURIComponent(reportId)}`, { signal });

export const updateAdminReportStatus = (reportId, status, adminNotes) =>
  request(`${ADMIN_URL}/reports/${encodeURIComponent(reportId)}/status`, {
    method: "PATCH",
    body: JSON.stringify({ status, admin_notes: adminNotes }),
  });

export const getAdminAuditLogs = (filters = {}, signal) =>
  request(`${ADMIN_URL}/audit-logs${queryString(filters)}`, { signal });

export const createReport = (report) =>
  request(`${API_BASE_URL}/api/reports`, {
    method: "POST",
    body: JSON.stringify(report),
  });

export const getDemandForecast = (filters, signal) =>
  request(`${API_BASE_URL}/ai/demand/forecast${queryString(filters)}`, { signal });
export const getDemandModelInfo = (filters, signal) =>
  request(`${API_BASE_URL}/ai/demand/model-info${queryString(filters)}`, { signal });
export const getSurplusForecast = (filters, signal) =>
  request(`${API_BASE_URL}/ai/surplus/forecast${queryString(filters)}`, { signal });
export const getSurplusModelInfo = (filters, signal) =>
  request(`${API_BASE_URL}/ai/surplus/model-info${queryString(filters)}`, { signal });
export const getPricingRecommendation = (listingId, signal) =>
  request(`${API_BASE_URL}/ai/pricing/recommendation/${encodeURIComponent(listingId)}`, { signal });
export const getStudentRecommendations = (filters = {}, signal) =>
  request(`${API_BASE_URL}/ai/recommendations/student${queryString(filters)}`, { signal });
export const getEventRestaurantMatches = (eventId, filters = {}, signal) =>
  request(`${API_BASE_URL}/ai/events/${encodeURIComponent(eventId)}/restaurant-matches${queryString(filters)}`, { signal });
export const getWasteSummary = (filters = {}, signal) =>
  request(`${API_BASE_URL}/ai/analytics/waste/summary${queryString(filters)}`, { signal });
export const getRestaurantWasteSummary = (restaurantId, filters = {}, signal) =>
  request(`${API_BASE_URL}/ai/analytics/waste/restaurants/${encodeURIComponent(restaurantId)}${queryString(filters)}`, { signal });
export const getWasteTrends = (filters = {}, signal) =>
  request(`${API_BASE_URL}/ai/analytics/waste/trends${queryString(filters)}`, { signal });
export const getRestaurantWasteTrends = (restaurantId, filters = {}, signal) =>
  request(`${API_BASE_URL}/ai/analytics/waste/restaurants/${encodeURIComponent(restaurantId)}/trends${queryString(filters)}`, { signal });
export const getAdminAnalyticsOverview = (filters = {}, signal) =>
  request(`${API_BASE_URL}/ai/analytics/admin/overview${queryString(filters)}`, { signal });
export const getAdminAnalyticsTrends = (filters = {}, signal) =>
  request(`${API_BASE_URL}/ai/analytics/admin/trends${queryString(filters)}`, { signal });
export const getAdminAnalyticsRestaurants = (filters = {}, signal) =>
  request(`${API_BASE_URL}/ai/analytics/admin/restaurants${queryString(filters)}`, { signal });
export const getAdminAnalyticsEvents = (filters = {}, signal) =>
  request(`${API_BASE_URL}/ai/analytics/admin/events${queryString(filters)}`, { signal });
export const getAdminAnalyticsModels = (signal) =>
  request(`${API_BASE_URL}/ai/analytics/admin/models`, { signal });
