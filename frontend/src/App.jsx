
import { BrowserRouter, Routes, Route } from "react-router-dom";

import Login from "./pages/Login";
import AdminDashboard from "./pages/AdminDashboard";
import StudentDashboard from "./pages/StudentDashboard";
import FoodDiscovery from "./pages/FoodDiscovery";
import FoodDetails from "./pages/FoodDetails";
import MyBookings from "./pages/MyBookings";
import BookingDetails from "./pages/BookingDetails";
import BookingConfirmation from "./pages/BookingConfirmation";
import MyOrders from "./pages/MyOrders";
import OrderDetails from "./pages/OrderDetails";
import RestaurantOrders from "./pages/RestaurantOrders";
import RestaurantInventory from "./pages/RestaurantInventory";
import RestaurantDashboard from "./pages/RestaurantDashboard";
import EventDashboard from "./pages/EventDashboard";
import MyEvents from "./pages/MyEvents";
import EventForm from "./pages/EventForm";
import EventDetails from "./pages/EventDetails";
import OrganizerQuotations from "./pages/OrganizerQuotations";
import RestaurantQuotations from "./pages/RestaurantQuotations";
import QuotationDetails from "./pages/QuotationDetails";
import EventOrderDetails from "./pages/EventOrderDetails";
import AdminUsers from "./pages/AdminUsers";
import AdminListings from "./pages/AdminListings";
import AdminBookings from "./pages/AdminBookings";
import AdminEvents from "./pages/AdminEvents";
import AdminReports from "./pages/AdminReports";
import AdminAuditLogs from "./pages/AdminAuditLogs";

import ProtectedRoute from "./components/ProtectedRoute";

function Home() {
  return (
    <div className="min-h-screen flex flex-col items-center justify-center bg-orange-50">
      <h1 className="text-4xl font-bold text-orange-600">
        Swiggy CampusSaver
      </h1>
      <p className="mt-4 text-gray-700">
        Smart Food Rescue & Campus Feast Network
      </p>
    </div>
  );
}

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/login" element={<Login />} />

        <Route
          path="/admin-dashboard"
          element={
            <ProtectedRoute allowedRoles={["admin"]}>
              <AdminDashboard />
            </ProtectedRoute>
          }
        />
        <Route path="/admin/users" element={<ProtectedRoute allowedRoles={["admin"]}><AdminUsers /></ProtectedRoute>} />
        <Route path="/admin/listings" element={<ProtectedRoute allowedRoles={["admin"]}><AdminListings /></ProtectedRoute>} />
        <Route path="/admin/bookings" element={<ProtectedRoute allowedRoles={["admin"]}><AdminBookings /></ProtectedRoute>} />
        <Route path="/admin/events" element={<ProtectedRoute allowedRoles={["admin"]}><AdminEvents /></ProtectedRoute>} />
        <Route path="/admin/reports" element={<ProtectedRoute allowedRoles={["admin"]}><AdminReports /></ProtectedRoute>} />
        <Route path="/admin/audit" element={<ProtectedRoute allowedRoles={["admin"]}><AdminAuditLogs /></ProtectedRoute>} />

        <Route
          path="/student-dashboard"
          element={
            <ProtectedRoute allowedRoles={["student"]}>
              <StudentDashboard />
            </ProtectedRoute>
          }
        />

        <Route
          path="/student-discovery"
          element={
            <ProtectedRoute allowedRoles={["student"]}>
              <FoodDiscovery />
            </ProtectedRoute>
          }
        />

        <Route
          path="/student-listings/:listingId"
          element={
            <ProtectedRoute allowedRoles={["student"]}>
              <FoodDetails />
            </ProtectedRoute>
          }
        />

        <Route
          path="/student-bookings"
          element={
            <ProtectedRoute allowedRoles={["student"]}>
              <MyBookings />
            </ProtectedRoute>
          }
        />

        <Route
          path="/student-bookings/:bookingId/confirmation"
          element={
            <ProtectedRoute allowedRoles={["student"]}>
              <BookingConfirmation />
            </ProtectedRoute>
          }
        />

        <Route
          path="/student-bookings/:bookingId"
          element={
            <ProtectedRoute allowedRoles={["student"]}>
              <BookingDetails />
            </ProtectedRoute>
          }
        />

        <Route
          path="/student-orders"
          element={
            <ProtectedRoute allowedRoles={["student"]}>
              <MyOrders />
            </ProtectedRoute>
          }
        />

        <Route
          path="/student-orders/:orderId"
          element={
            <ProtectedRoute allowedRoles={["student"]}>
              <OrderDetails audience="student" />
            </ProtectedRoute>
          }
        />

        <Route
          path="/restaurant-orders"
          element={
            <ProtectedRoute allowedRoles={["restaurant_partner"]}>
              <RestaurantOrders />
            </ProtectedRoute>
          }
        />

        <Route
          path="/restaurant-quotations"
          element={
            <ProtectedRoute allowedRoles={["restaurant_partner"]}>
              <RestaurantQuotations />
            </ProtectedRoute>
          }
        />

        <Route
          path="/restaurant-orders/:orderId"
          element={
            <ProtectedRoute allowedRoles={["restaurant_partner"]}>
              <OrderDetails audience="restaurant" />
            </ProtectedRoute>
          }
        />

        <Route
          path="/restaurant-inventory"
          element={
            <ProtectedRoute allowedRoles={["restaurant_partner"]}>
              <RestaurantInventory />
            </ProtectedRoute>
          }
        />

        <Route
          path="/restaurant-dashboard"
          element={
            <ProtectedRoute allowedRoles={["restaurant_partner"]}>
              <RestaurantDashboard />
            </ProtectedRoute>
          }
        />

        <Route
          path="/event-dashboard"
          element={
            <ProtectedRoute allowedRoles={["event_organizer"]}>
              <EventDashboard />
            </ProtectedRoute>
          }
        />

        <Route
          path="/events"
          element={
            <ProtectedRoute allowedRoles={["event_organizer"]}>
              <MyEvents />
            </ProtectedRoute>
          }
        />

        <Route
          path="/events/new"
          element={
            <ProtectedRoute allowedRoles={["event_organizer"]}>
              <EventForm />
            </ProtectedRoute>
          }
        />

        <Route
          path="/events/:eventId/edit"
          element={
            <ProtectedRoute allowedRoles={["event_organizer"]}>
              <EventForm />
            </ProtectedRoute>
          }
        />

        <Route
          path="/events/:eventId"
          element={
            <ProtectedRoute allowedRoles={["event_organizer"]}>
              <EventDetails />
            </ProtectedRoute>
          }
        />

        <Route
          path="/events/:eventId/quotations"
          element={
            <ProtectedRoute allowedRoles={["event_organizer"]}>
              <OrganizerQuotations />
            </ProtectedRoute>
          }
        />

        <Route
          path="/quotations/:quotationId"
          element={
            <ProtectedRoute allowedRoles={["event_organizer", "restaurant_partner"]}>
              <QuotationDetails />
            </ProtectedRoute>
          }
        />

        <Route
          path="/event-orders/:orderId"
          element={
            <ProtectedRoute allowedRoles={["event_organizer", "restaurant_partner"]}>
              <EventOrderDetails />
            </ProtectedRoute>
          }
        />
      </Routes>
    </BrowserRouter>
  );
}

export default App;
