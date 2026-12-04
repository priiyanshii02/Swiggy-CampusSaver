function FoodFilters({ categories, filters, onChange, onClear }) {
  return (
    <section
      aria-label="Food filters"
      className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200"
    >
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        <label className="space-y-2 text-sm font-medium text-slate-700">
          Category
          <select
            value={filters.category}
            onChange={(event) => onChange("category", event.target.value)}
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2.5"
          >
            <option value="">All categories</option>
            {categories.map((category) => (
              <option key={category} value={category}>
                {category}
              </option>
            ))}
          </select>
        </label>

        <label className="space-y-2 text-sm font-medium text-slate-700">
          Minimum discounted price (₹)
          <input
            type="number"
            min="0"
            step="0.01"
            value={filters.min_price}
            onChange={(event) => onChange("min_price", event.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2.5"
          />
        </label>

        <label className="space-y-2 text-sm font-medium text-slate-700">
          Maximum discounted price (₹)
          <input
            type="number"
            min="0"
            step="0.01"
            value={filters.max_price}
            onChange={(event) => onChange("max_price", event.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2.5"
          />
        </label>

        <label className="space-y-2 text-sm font-medium text-slate-700">
          Campus or pickup location
          <input
            type="search"
            value={filters.location}
            onChange={(event) => onChange("location", event.target.value)}
            placeholder="e.g. North Campus"
            className="w-full rounded-lg border border-slate-300 px-3 py-2.5"
          />
        </label>

        <label className="space-y-2 text-sm font-medium text-slate-700">
          Restaurant
          <input
            type="search"
            value={filters.restaurant}
            onChange={(event) => onChange("restaurant", event.target.value)}
            placeholder="Restaurant name"
            className="w-full rounded-lg border border-slate-300 px-3 py-2.5"
          />
        </label>

        <label className="space-y-2 text-sm font-medium text-slate-700">
          Pickup available at
          <input
            type="time"
            value={filters.pickup_time}
            onChange={(event) => onChange("pickup_time", event.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2.5"
          />
        </label>
      </div>

      <div className="mt-5 flex flex-col gap-4 border-t border-slate-100 pt-4 sm:flex-row sm:items-center sm:justify-between">
        <label className="flex items-center gap-2 text-sm font-medium text-slate-700">
          <input
            type="checkbox"
            checked={filters.available_only}
            onChange={(event) => onChange("available_only", event.target.checked)}
            className="h-4 w-4 rounded border-slate-300 accent-orange-600"
          />
          Available food only
        </label>
        <button
          type="button"
          onClick={onClear}
          className="self-start text-sm font-semibold text-orange-700 hover:text-orange-800 sm:self-auto"
        >
          Clear filters
        </button>
      </div>
    </section>
  );
}

export default FoodFilters;
