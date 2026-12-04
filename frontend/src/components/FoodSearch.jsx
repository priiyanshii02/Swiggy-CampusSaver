function FoodSearch({ value, onChange }) {
  return (
    <label className="block space-y-2 text-sm font-medium text-slate-700">
      Search food and restaurants
      <input
        type="search"
        value={value}
        onChange={(event) => onChange(event.target.value)}
        placeholder="Search by food, restaurant, category, or description"
        className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2.5 outline-none focus:border-orange-500 focus:ring-2 focus:ring-orange-100"
      />
    </label>
  );
}

export default FoodSearch;
