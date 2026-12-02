
import Navbar from "../components/Navbar";

function EventDashboard() {
  return (
    <div className="min-h-screen bg-orange-50">
      <Navbar />

      <main className="p-8">
        <h2 className="text-3xl font-bold text-gray-800">
          Welcome, Event Organizer!
        </h2>

        <p className="mt-2 text-gray-600">
          Organize campus feasts and manage bulk food orders.
        </p>

        <div className="mt-8 grid grid-cols-1 gap-6 md:grid-cols-3">
          <div className="rounded-xl bg-white p-6 shadow">
            <h3 className="text-xl font-semibold text-orange-600">
              Create Campus Event
            </h3>
            <p className="mt-2 text-gray-500">
              Plan food arrangements for college events.
            </p>
          </div>

          <div className="rounded-xl bg-white p-6 shadow">
            <h3 className="text-xl font-semibold text-orange-600">
              Bulk Food Orders
            </h3>
            <p className="mt-2 text-gray-500">
              Manage bulk food requirements and orders.
            </p>
          </div>

          <div className="rounded-xl bg-white p-6 shadow">
            <h3 className="text-xl font-semibold text-orange-600">
              Event Quotations
            </h3>
            <p className="mt-2 text-gray-500">
              View and manage restaurant quotations.
            </p>
          </div>
        </div>
      </main>
    </div>
  );
}

export default EventDashboard;
