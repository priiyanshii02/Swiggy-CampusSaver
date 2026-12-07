import { useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";

import FoodFilters from "../components/FoodFilters";
import FoodListingCard from "../components/FoodListingCard";
import FoodSearch from "../components/FoodSearch";
import StudentShell from "../components/StudentShell";
import { getStudentCategories, getStudentListings } from "../services/api";

const pageSize = 9;

const initialFilters = (searchQueryKey = "") => {
  const searchParams = new URLSearchParams(searchQueryKey || window.location.search);
  const requestedSort = searchParams.get("sort_by");
  const sortBy = ["price_asc", "price_desc", "newest", "discount_desc"]
    .includes(requestedSort)
    ? requestedSort
    : "newest";
  return {
    q: searchParams.get("q") || "",
    category: searchParams.get("category") || "",
    min_price: "",
    max_price: "",
    location: searchParams.get("location") || "",
    restaurant: "",
    pickup_time: "",
    available_only: true,
    sort_by: sortBy,
  };
};

function FoodDiscovery() {
  const [searchParams] = useSearchParams();
  const searchQueryKey = searchParams.toString();
  return <FoodDiscoveryContent key={searchQueryKey} searchQueryKey={searchQueryKey} />;
}

function FoodDiscoveryContent({ searchQueryKey }) {
  const [filters, setFilters] = useState(() => initialFilters(searchQueryKey));
  const [appliedFilters, setAppliedFilters] = useState(() => initialFilters(searchQueryKey));
  const [categories, setCategories] = useState([]);
  const [categoryError, setCategoryError] = useState("");
  const [listingResponse, setListingResponse] = useState(null);
  const [page, setPage] = useState(1);

  useEffect(() => {
    const controller = new AbortController();
    getStudentCategories(controller.signal)
      .then((response) => setCategories(response.categories))
      .catch((requestError) => {
        if (requestError.name !== "AbortError") {
          setCategoryError(requestError.message);
        }
      });

    return () => controller.abort();
  }, []);

  useEffect(() => {
    const timeoutId = window.setTimeout(
      () => setAppliedFilters(filters),
      300,
    );
    return () => window.clearTimeout(timeoutId);
  }, [filters]);

  const requestKey = JSON.stringify({ filters: appliedFilters, page });
  const filtersPending = JSON.stringify(filters) !== JSON.stringify(appliedFilters);
  const currentResponse = listingResponse?.key === requestKey
    ? listingResponse
    : null;
  const results = currentResponse?.results || null;
  const loading = filtersPending || currentResponse === null;
  const error = currentResponse?.error || categoryError;

  useEffect(() => {
    const controller = new AbortController();

    getStudentListings(
      { ...appliedFilters, page, page_size: pageSize },
      controller.signal,
    )
      .then((response) => {
        setListingResponse({ key: requestKey, results: response, error: "" });
      })
      .catch((requestError) => {
        if (requestError.name !== "AbortError") {
          setListingResponse({
            key: requestKey,
            results: null,
            error: requestError.message,
          });
        }
      });

    return () => controller.abort();
  }, [appliedFilters, page, requestKey]);

  const updateFilter = (name, value) => {
    setFilters((current) => ({ ...current, [name]: value }));
    setPage(1);
  };

  const clearFilters = () => {
    const cleared = {
      q: "",
      category: "",
      min_price: "",
      max_price: "",
      location: "",
      restaurant: "",
      pickup_time: "",
      available_only: true,
      sort_by: "newest",
    };
    setFilters(cleared);
    setPage(1);
  };

  const campuses = useMemo(
    () =>
      Array.from(
        new Set(
          (results?.items || [])
            .map((item) => item.campus_location || item.location)
            .filter((loc) => typeof loc === "string" && loc.trim().length > 0),
        ),
      ).sort(),
    [results],
  );

  return (
    <StudentShell
      activeNav="surplus"
      campuses={campuses}
      selectedCampus={filters.location || "all"}
      onCampusChange={(campus) => updateFilter("location", campus === "all" ? "" : campus)}
      searchValue={filters.q}
      onSearchChange={(value) => updateFilter("q", value)}
      onSearchSubmit={(value) => updateFilter("q", value)}
    >
      <main className="mx-auto max-w-7xl py-2">
        <header className="mb-7">
          <Link
            to="/student-dashboard"
            className="text-sm font-semibold text-orange-700 hover:text-orange-800"
          >
            ← Student dashboard
          </Link>
          <p className="mt-5 text-sm font-semibold uppercase tracking-wide text-orange-600">
            Food discovery
          </p>
          <h1 className="mt-1 text-3xl font-bold text-slate-900">
            Find food near campus
          </h1>
          <p className="mt-2 text-slate-600">
            Browse current offers and surplus food from campus restaurants.
          </p>
        </header>

        {error && (
          <div
            role="alert"
            className="mb-5 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800"
          >
            {error}
          </div>
        )}

        <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_auto] lg:items-end">
          <FoodSearch
            value={filters.q}
            onChange={(value) => updateFilter("q", value)}
          />
          <label className="space-y-2 text-sm font-medium text-slate-700">
            Sort listings
            <select
              value={filters.sort_by}
              onChange={(event) => updateFilter("sort_by", event.target.value)}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2.5 lg:min-w-56"
            >
              <option value="newest">Newest first</option>
              <option value="price_asc">Price: low to high</option>
              <option value="price_desc">Price: high to low</option>
              <option value="discount_desc">Highest discount</option>
            </select>
          </label>
        </div>

        <div className="mt-5">
          <FoodFilters
            categories={categories}
            filters={filters}
            onChange={updateFilter}
            onClear={clearFilters}
          />
        </div>

        <div className="mt-6 flex flex-wrap items-center justify-between gap-3">
          <p className="text-sm text-slate-600" aria-live="polite">
            {results
              ? `${results.total} listing${results.total === 1 ? "" : "s"} found`
              : "Loading listings..."}
          </p>
          {results?.total > 0 && (
            <p className="text-sm text-slate-500">
              Page {results.page} of {results.pages}
            </p>
          )}
        </div>

        {loading && (
          <p className="py-12 text-center text-slate-600" role="status">
            Loading food listings...
          </p>
        )}

        {!loading && results?.items.length === 0 && (
          <div className="mt-4 rounded-2xl bg-white px-6 py-12 text-center shadow-sm">
            <h2 className="text-xl font-semibold text-slate-900">
              No matching food found
            </h2>
            <p className="mt-2 text-slate-600">
              Try changing your search or clearing some filters.
            </p>
          </div>
        )}

        {!loading && results?.items.length > 0 && (
          <>
            <div className="mt-4 grid gap-6 sm:grid-cols-2 xl:grid-cols-3">
              {results.items.map((listing) => (
                <FoodListingCard key={listing.id} listing={listing} />
              ))}
            </div>
            {results.pages > 1 && (
              <nav
                aria-label="Food listing pages"
                className="mt-8 flex items-center justify-center gap-4"
              >
                <button
                  type="button"
                  disabled={page <= 1 || loading}
                  onClick={() => setPage((current) => Math.max(1, current - 1))}
                  className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-700 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  Previous
                </button>
                <span className="text-sm text-slate-600">
                  Page {page} of {results.pages}
                </span>
                <button
                  type="button"
                  disabled={page >= results.pages || loading}
                  onClick={() => setPage((current) => current + 1)}
                  className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-700 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  Next
                </button>
              </nav>
            )}
          </>
        )}
      </main>
    </StudentShell>
  );
}

export default FoodDiscovery;
