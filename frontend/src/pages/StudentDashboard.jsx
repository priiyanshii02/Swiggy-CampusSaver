
import Navbar from "../components/Navbar";

function StudentDashboard() {
  return (
    <div className="min-h-screen bg-orange-50">
      <Navbar />

      <main className="p-8">
        <h2 className="text-3xl font-bold text-gray-800">
          Welcome, Student!
        </h2>

        <p className="mt-2 text-gray-600">
          Discover affordable meals and help reduce food waste.
        </p>

        <div className="mt-8 grid grid-cols-1 gap-6 md:grid-cols-3">
          <div className="rounded-xl bg-white p-6 shadow">
            <h3 className="text-xl font-semibold text-orange-600">
              Browse Surplus Food
            </h3>
            <p className="mt-2 text-gray-500">
              Explore affordable surplus meals near your campus.
            </p>
          </div>

          <div className="rounded-xl bg-white p-6 shadow">
            <h3 className="text-xl font-semibold text-orange-600">
              My Bookings
            </h3>
            <p className="mt-2 text-gray-500">
              View your food reservations and orders.
            </p>
          </div>

          <div className="rounded-xl bg-white p-6 shadow">
            <h3 className="text-xl font-semibold text-orange-600">
              Campus Feasts
            </h3>
            <p className="mt-2 text-gray-500">
              Explore upcoming campus food events.
            </p>
          </div>
        </div>
      </main>
    </div>
  );
}

export default StudentDashboard;
