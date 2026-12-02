
import Navbar from "../components/Navbar";

function RestaurantDashboard() {
  return (
    <div className="min-h-screen bg-orange-50">
      <Navbar />

      <main className="p-8">
        <h2 className="text-3xl font-bold text-gray-800">
          Welcome, Restaurant Partner!
        </h2>

        <p className="mt-2 text-gray-600">
          Manage your restaurant and reduce food wastage.
        </p>

        <div className="mt-8 grid grid-cols-1 gap-6 md:grid-cols-3">
          <div className="rounded-xl bg-white p-6 shadow">
            <h3 className="text-xl font-semibold text-orange-600">
              Add Food Listings
            </h3>
            <p className="mt-2 text-gray-500">
              List your surplus meals at affordable prices.
            </p>
          </div>

          <div className="rounded-xl bg-white p-6 shadow">
            <h3 className="text-xl font-semibold text-orange-600">
              Manage Orders
            </h3>
            <p className="mt-2 text-gray-500">
              View and manage student bookings.
            </p>
          </div>

          <div className="rounded-xl bg-white p-6 shadow">
            <h3 className="text-xl font-semibold text-orange-600">
              Restaurant Analytics
            </h3>
            <p className="mt-2 text-gray-500">
              Track sales and surplus food saved.
            </p>
          </div>
        </div>
      </main>
    </div>
  );
}

export default RestaurantDashboard;
