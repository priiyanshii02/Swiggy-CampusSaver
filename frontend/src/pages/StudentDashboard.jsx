import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import FoodListingCard from "../components/FoodListingCard";
import StudentRecommendations from "./ai/StudentRecommendations";
import Navbar from "../components/Navbar";
import { getStudentCategories, getStudentListings } from "../services/api";

const getStudentName = () => {
  try {
    const user = JSON.parse(localStorage.getItem("user") || "null");
    return user?.full_name?.trim().split(/\s+/)[0] || "Student";
  } catch {
    return "Student";
  }
};

function StudentDashboard() {
  const [dashboard, setDashboard] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    Promise.all([
      getStudentListings(
        { page: 1, page_size: 4, sort_by: "newest", available_only: true },
        controller.signal,
      ),
      getStudentListings(
        { page: 1, page_size: 4, sort_by: "discount_desc", available_only: true },
        controller.signal,
      ),
      getStudentListings(
        { category: "meals", page: 1, page_size: 1, available_only: true },
        controller.signal,
      ),
      getStudentCategories(controller.signal),
    ])
      .then(([recent, offers, meals, categoryResponse]) => {
        setDashboard({
          recent,
          offers,
          meals,
          categories: categoryResponse.categories,
        });
      })
      .catch((requestError) => {
        if (requestError.name !== "AbortError") setError(requestError.message);
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });

    return () => controller.abort();
  }, [reloadKey]);

  return (
    <div className="min-h-screen bg-orange-50">
      <Navbar />
      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
        <section className="rounded-3xl bg-gradient-to-r from-orange-600 to-amber-500 px-6 py-9 text-white shadow-sm sm:px-10">
          <p className="text-sm font-semibold uppercase tracking-wide text-orange-100">
            Student food discovery
          </p>
          <h1 className="mt-2 text-3xl font-bold sm:text-4xl">
            Welcome, {getStudentName()}!
          </h1>
          <p className="mt-3 max-w-2xl text-orange-50">
            Discover fresh surplus meals, save on campus favourites, and help
            reduce food waste.
          </p>
          <Link
            to="/student-discovery"
            className="mt-6 inline-flex rounded-xl bg-white px-5 py-3 font-semibold text-orange-700 shadow-sm hover:bg-orange-50"
          >
            Explore available food
          </Link>
        </section>

        {error && (
          <div
            role="alert"
            className="mt-6 flex flex-col gap-3 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800 sm:flex-row sm:items-center sm:justify-between"
          >
            <span>{error}</span>
            <button
              type="button"
              onClick={() => {
                setError("");
                setLoading(true);
                setReloadKey((current) => current + 1);
              }}
              className="self-start font-semibold underline sm:self-auto"
            >
              Try again
            </button>
          </div>
        )}

        <section
          aria-label="Food discovery summary"
          className="mt-7 grid gap-4 sm:grid-cols-3"
        >
          <article className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
            <p className="text-sm font-medium text-slate-500">Available meals</p>
            <p className="mt-2 text-3xl font-bold text-orange-600">
              {loading ? "—" : dashboard?.meals.total ?? 0}
            </p>
          </article>
          <article className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
            <p className="text-sm font-medium text-slate-500">Food categories</p>
            <p className="mt-2 text-3xl font-bold text-slate-900">
              {loading ? "—" : dashboard?.categories.length ?? 0}
            </p>
          </article>
          <article className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
            <p className="text-sm font-medium text-slate-500">
              Current food offers
            </p>
            <p className="mt-2 text-3xl font-bold text-slate-900">
              {loading ? "—" : dashboard?.recent.total ?? 0}
            </p>
          </article>
        </section>

        <section className="mt-9">
          <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
            <div>
              <h2 className="text-2xl font-bold text-slate-900">
                Browse by category
              </h2>
              <p className="mt-1 text-sm text-slate-600">
                Categories with currently available food.
              </p>
            </div>
            <Link
              to="/student-discovery"
              className="text-sm font-semibold text-orange-700 hover:text-orange-800"
            >
              View all food →
            </Link>
          </div>
          {loading ? (
            <p className="rounded-xl bg-white p-5 text-sm text-slate-500" role="status">
              Loading food categories...
            </p>
          ) : dashboard?.categories.length ? (
            <div className="flex flex-wrap gap-3">
              {dashboard.categories.map((category) => (
                <Link
                  key={category}
                  to={`/student-discovery?category=${encodeURIComponent(category)}`}
                  className="rounded-full bg-white px-4 py-2 text-sm font-semibold capitalize text-slate-700 shadow-sm ring-1 ring-slate-200 hover:text-orange-700"
                >
                  {category}
                </Link>
              ))}
            </div>
          ) : (
            <p className="rounded-xl bg-white p-5 text-sm text-slate-600">
              Food categories will appear here when listings are available.
            </p>
          )}
        </section>

        <section className="mt-10">
          <div className="mb-4">
            <h2 className="text-2xl font-bold text-slate-900">
              Recently added
            </h2>
            <p className="mt-1 text-sm text-slate-600">
              The latest published food listings around campus.
            </p>
          </div>
          {loading ? (
            <p className="rounded-xl bg-white p-5 text-sm text-slate-500" role="status">
              Loading recent food...
            </p>
          ) : dashboard?.recent.items.length ? (
            <div className="grid gap-6 sm:grid-cols-2 xl:grid-cols-4">
              {dashboard.recent.items.map((listing) => (
                <FoodListingCard key={listing.id} listing={listing} />
              ))}
            </div>
          ) : (
            <p className="rounded-xl bg-white p-6 text-slate-600">
              No food listings are available right now. Please check back soon.
            </p>
          )}
        </section>

        <section className="mt-10 pb-8">
          <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
            <div>
              <h2 className="text-2xl font-bold text-slate-900">
                Best discounts
              </h2>
              <p className="mt-1 text-sm text-slate-600">
                Available listings ranked by percentage saved.
              </p>
            </div>
            <Link
              to="/student-discovery?sort_by=discount_desc"
              className="text-sm font-semibold text-orange-700 hover:text-orange-800"
            >
              Explore offers →
            </Link>
          </div>
          {loading ? (
            <p className="rounded-xl bg-white p-5 text-sm text-slate-500" role="status">
              Loading offers...
            </p>
          ) : dashboard?.offers.items.length ? (
            <div className="grid gap-6 sm:grid-cols-2 xl:grid-cols-4">
              {dashboard.offers.items.map((listing) => (
                <FoodListingCard key={listing.id} listing={listing} />
              ))}
            </div>
          ) : (
            <p className="rounded-xl bg-white p-6 text-slate-600">
              No discounted food listings are available right now.
            </p>
          )}
        </section>

        <StudentRecommendations embedded />
      </main>
    </div>
  );
}

export default StudentDashboard;
