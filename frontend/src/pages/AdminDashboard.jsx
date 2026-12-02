
import Navbar from "../components/Navbar";

function AdminDashboard() {
  return (
    <div className="min-h-screen bg-orange-50">
      <Navbar />

      <main className="p-8">
        <h2 className="text-3xl font-bold text-gray-800">
          Welcome, Admin!
        </h2>

        <p className="mt-2 text-gray-600">
          Manage your CampusSaver platform from here.
        </p>

        <div className="mt-8 grid grid-cols-1 gap-6 md:grid-cols-3">
          <div className="rounded-xl bg-white p-6 shadow">
            <h3 className="text-xl font-semibold text-orange-600">
              User Management
            </h3>
            <p className="mt-2 text-gray-500">
              Manage students and partners.
            </p>
          </div>

          <div className="rounded-xl bg-white p-6 shadow">
            <h3 className="text-xl font-semibold text-orange-600">
              Food Listings
            </h3>
            <p className="mt-2 text-gray-500">
              Monitor surplus food listings.
            </p>
          </div>

          <div className="rounded-xl bg-white p-6 shadow">
            <h3 className="text-xl font-semibold text-orange-600">
              Platform Analytics
            </h3>
            <p className="mt-2 text-gray-500">
              View platform activity and reports.
            </p>
          </div>
        </div>
      </main>
    </div>
  );
}

export default AdminDashboard;
