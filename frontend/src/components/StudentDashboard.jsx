import React, { useMemo, useState } from "react";
import StudentShell from "./StudentShell";
import {
  BookingsCalendarIcon,
  ClockIcon,
  OrdersBoxIcon,
} from "./StudentIcons";
import "./StudentDashboard.css";

const defaults = [
  { id: "meals", name: "Meals", emoji: "🍛" },
  { id: "snacks", name: "Snacks", emoji: "🥟" },
  { id: "beverages", name: "Beverages", emoji: "🥤" },
  { id: "desserts", name: "Desserts", emoji: "🍰" },
  { id: "bakery", name: "Bakery", emoji: "🥐" },
  { id: "produce", name: "Produce", emoji: "🍎" },
];

const val = (...xs) => xs.find((x) => x !== undefined && x !== null && x !== "");
const name = (m) => val(m.name, m.food_name, m.title, "Campus meal");
const img = (m) => val(m.image_url, m.image, m.photo_url, "");
const category = (m) => val(m.category?.name, m.category, "Meals");
const restaurant = (m) => val(m.restaurant_name, m.restaurant?.name, m.partner_name, "Campus restaurant");
const campusOf = (m) => val(m.campus_location, m.location, "");
const price = (m) => val(m.discounted_price, m.price, m.selling_price);
const original = (m) => val(m.original_price, m.mrp, m.regular_price);
const pickup = (m) => val(m.pickup_window, m.pickup_time, m.collection_window, "Check pickup time");
const rupees = (n) => (n == null ? "" : `₹${Number(n).toFixed(0)}`);

function MealCard({ meal, onBook }) {
  const [imageFailed, setImageFailed] = useState(false);
  const p = price(meal);
  const op = original(meal);
  const discount = val(
    meal.discount_percentage,
    Number(op) > 0 ? Math.round((1 - Number(p) / Number(op)) * 100) : null,
  );
  const qty = val(meal.quantity_available, meal.available_quantity, meal.quantity);
  const sold = meal.is_available === false || meal.availability_status === "sold_out" || Number(qty) === 0;
  const imageSrc = !imageFailed ? img(meal) : "";

  return (
    <article className="cs-meal-card">
      <div className="cs-photo">
        {imageSrc ? (
          <img
            src={imageSrc}
            alt={name(meal)}
            loading="lazy"
            onError={() => setImageFailed(true)}
          />
        ) : (
          <span>🍽️</span>
        )}
        {discount != null && discount > 0 && <b className="cs-discount">{discount}% OFF</b>}
        <b className={sold ? "cs-available sold" : "cs-available"}>
          {sold ? "Sold out" : "Available"}
        </b>
      </div>
      <div className="cs-meal-body">
        <small className="cs-category-label">{category(meal)}</small>
        <h3>{name(meal)}</h3>
        <p className="cs-restaurant">{restaurant(meal)}</p>
        <div className="cs-price">
          <strong>{rupees(p)}</strong>
          {op != null && Number(op) > Number(p) && <del>{rupees(op)}</del>}
        </div>
        <div className="cs-meta">
          <span style={{ display: "inline-flex", alignItems: "center", gap: 4 }}>
            <ClockIcon />
            {pickup(meal)}
          </span>
          {qty != null && <span>{qty} portions</span>}
        </div>
        <button
          type="button"
          className="cs-book"
          disabled={sold}
          onClick={() => onBook?.(meal)}
        >
          {sold ? "Sold out" : "Book now"} →
        </button>
      </div>
    </article>
  );
}

export default function StudentDashboard({
  meals = [],
  hotDeals,
  recentMeals,
  categories = defaults,
  campuses = [],
  activeOrders = [],
  stats = {},
  upcomingPickup,
  onBookMeal,
  onNavigate,
  onViewOrders,
  onOpenOrder,
  onSearch,
  onViewAllMeals,
  activeNav = "home",
  loading = false,
  error = "",
  onRetry,
}) {
  const [search, setSearch] = useState("");
  const [selected, setSelected] = useState("all");
  const [selectedCampus, setSelectedCampus] = useState("all");

  const filterList = useMemo(() => {
    const query = search.trim().toLowerCase();
    return (list) =>
      list.filter((m) => {
        const matchesQuery =
          !query ||
          `${name(m)} ${restaurant(m)} ${category(m)} ${campusOf(m)}`
            .toLowerCase()
            .includes(query);
        const matchesCat =
          selected === "all" ||
          category(m).toLowerCase() === selected.toLowerCase();
        const matchesCampus =
          selectedCampus === "all" ||
          campusOf(m).toLowerCase() === selectedCampus.toLowerCase();
        return matchesQuery && matchesCat && matchesCampus;
      });
  }, [search, selected, selectedCampus]);

  const hotSource = hotDeals ?? meals;
  const filteredHot = useMemo(() => filterList(hotSource), [filterList, hotSource]);
  const hotShown = filteredHot.slice(0, 4);

  const recentSource = recentMeals ?? meals;
  const filteredRecent = useMemo(() => {
    const allFiltered = filterList(recentSource);
    const shownIds = new Set(hotShown.map((m) => m.id ?? m.food_id));
    const distinct = allFiltered.filter((m) => !shownIds.has(m.id ?? m.food_id));
    return distinct.length ? distinct : allFiltered;
  }, [filterList, recentSource, hotShown]);

  const maxDiscount = useMemo(() => {
    const pool = [...hotSource, ...recentSource];
    return pool.reduce((best, m) => {
      const p = Number(price(m));
      const op = Number(original(m));
      const pct = val(
        m.discount_percentage,
        op > 0 ? Math.round((1 - p / op) * 100) : 0,
      );
      return Math.max(best, Number(pct) || 0);
    }, 0);
  }, [hotSource, recentSource]);

  const moneySaved = stats.totalSavings ?? 0;
  const go = (key) => onNavigate?.(key);
  const showAll = () => {
    if (onViewAllMeals) {
      onViewAllMeals(selectedCampus !== "all" ? selectedCampus : "");
    } else {
      go("surplus");
    }
  };

  return (
    <StudentShell
      activeNav={activeNav}
      campuses={campuses}
      selectedCampus={selectedCampus}
      onCampusChange={setSelectedCampus}
      searchValue={search}
      onSearchChange={setSearch}
      onSearchSubmit={(query) => onSearch?.(query)}
      activeOrders={activeOrders}
    >
      {error && (
        <div
          role="alert"
          style={{
            marginBottom: 16,
            padding: "12px 16px",
            borderRadius: 12,
            border: "1px solid #fecaca",
            background: "#fef2f2",
            color: "#991b1b",
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            gap: 12,
          }}
        >
          <span>{error}</span>
          {onRetry && (
            <button
              type="button"
              onClick={onRetry}
              style={{
                border: 0,
                background: "transparent",
                color: "#991b1b",
                fontWeight: 700,
                textDecoration: "underline",
                cursor: "pointer",
              }}
            >
              Try again
            </button>
          )}
        </div>
      )}

      <section className="cs-hero">
        <div className="cs-hero-copy">
          <span className="cs-eyebrow">✦ SMART SURPLUS MEAL DROPS</span>
          <h1>
            Hungry? Find your
            <br />
            next campus favourite.
          </h1>
          <p>Delicious meals, exciting discounts, and less food waste.</p>
          <button type="button" onClick={showAll}>
            Explore meals <b>→</b>
          </button>
        </div>
        <div className="cs-hero-food" aria-hidden="true">
          <span>🍛</span>
          <b>
            {maxDiscount > 0 ? "UP TO" : "CAMPUS"}
            <br />
            <strong>{maxDiscount > 0 ? `${maxDiscount}% OFF` : "DEALS"}</strong>
          </b>
        </div>
      </section>

      <div className="cs-layout">
        <div className="cs-center">
          <section className="cs-section">
            <div className="cs-heading">
              <div>
                <h2>Browse by category</h2>
                <p>Find something delicious for today</p>
              </div>
              <button
                type="button"
                onClick={() => {
                  setSelected("all");
                  setSelectedCampus("all");
                  setSearch("");
                }}
              >
                {selected !== "all" || selectedCampus !== "all" || search
                  ? "Reset filters →"
                  : "View all →"}
              </button>
            </div>
            <div className="cs-categories">
              {categories.map((c) => {
                const catKey = c.id ?? c.name;
                const catLabel = c.name ?? c.label;
                const isSelected =
                  selected.toLowerCase() === String(catKey).toLowerCase() ||
                  selected.toLowerCase() === String(catLabel).toLowerCase();
                return (
                  <button
                    type="button"
                    key={catKey}
                    className={isSelected ? "cs-cat selected" : "cs-cat"}
                    onClick={() => setSelected(isSelected ? "all" : String(catKey))}
                  >
                    <span>{c.emoji ?? "🍽️"}</span>
                    <b>{catLabel}</b>
                  </button>
                );
              })}
            </div>
          </section>

          <section className="cs-section">
            <div className="cs-heading">
              <div>
                <h2>🔥 Hot deals near you</h2>
                <p>Top discounted meals at campus-friendly prices</p>
              </div>
              <button type="button" onClick={showAll}>
                View all →
              </button>
            </div>
            {loading ? (
              <div className="cs-empty" role="status">
                ⏳<b>Loading meals...</b>
                <span>Fetching fresh surplus offers from campus kitchens.</span>
              </div>
            ) : hotShown.length ? (
              <div className="cs-meals">
                {hotShown.map((m, i) => (
                  <MealCard key={m.id ?? m.food_id ?? i} meal={m} onBook={onBookMeal} />
                ))}
              </div>
            ) : (
              <div className="cs-empty">
                🍽️<b>No meals found</b>
                <span>Try clearing filters or searching another keyword.</span>
              </div>
            )}
          </section>

          <section className="cs-section">
            <div className="cs-heading">
              <div>
                <h2>Recently added</h2>
                <p>New listings from campus restaurants</p>
              </div>
              <button type="button" onClick={() => go("recommended")}>
                Recommended for you →
              </button>
            </div>
            {loading ? (
              <div className="cs-empty" role="status">
                ⏳<b>Loading recent meals...</b>
              </div>
            ) : filteredRecent.length ? (
              <div className="cs-meals">
                {filteredRecent.slice(0, 4).map((m, i) => (
                  <MealCard key={`new-${m.id ?? i}`} meal={m} onBook={onBookMeal} />
                ))}
              </div>
            ) : (
              <div className="cs-empty">
                ✨<b>New meals are on their way</b>
              </div>
            )}
          </section>
        </div>

        <aside className="cs-right">
          <section className="cs-side-card cs-savings">
            <h3>
              <OrdersBoxIcon width={15} height={15} /> Your savings
            </h3>
            <strong>{rupees(moneySaved) || "₹0"}</strong>
            <p>
              {stats.completedOrders
                ? `Across ${stats.completedOrders} CampusSaver order(s)`
                : "Saved with CampusSaver"}
            </p>
            <div className="cs-bars">
              <i />
              <i />
              <i />
              <i />
              <i />
            </div>
            <button type="button" onClick={onViewOrders ?? (() => go("orders"))}>
              View my orders →
            </button>
          </section>

          <section className="cs-side-card cs-pickup">
            <h3>
              <BookingsCalendarIcon width={15} height={15} /> Upcoming pickup
            </h3>
            {upcomingPickup ? (
              <>
                <div className="cs-pickup-row">
                  {img(upcomingPickup) ? (
                    <img src={img(upcomingPickup)} alt={name(upcomingPickup)} />
                  ) : (
                    <span>🍱</span>
                  )}
                  <div>
                    <b>{name(upcomingPickup)}</b>
                    <small>{pickup(upcomingPickup)}</small>
                    {upcomingPickup.status && (
                      <small style={{ color: "#167543", textTransform: "capitalize", fontWeight: 700 }}>
                        {String(upcomingPickup.status).replaceAll("_", " ")}
                      </small>
                    )}
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => {
                    if (onOpenOrder && upcomingPickup.id) onOpenOrder(upcomingPickup.id);
                    else if (onViewOrders) onViewOrders();
                    else go("orders");
                  }}
                >
                  View details →
                </button>
              </>
            ) : (
              <p className="cs-muted">🛍️ Your next pickup will appear here.</p>
            )}
          </section>

          <section className="cs-side-card cs-impact">
            <span>🌿</span>
            <h3>Good food deserves a second chance.</h3>
            <p>Every eligible meal rescued helps build a greener campus.</p>
            <div>
              <b>{stats.availableMeals ?? meals.length}</b>
              <small>Portions left</small>
              <b>{stats.activeOffers ?? meals.length}</b>
              <small>Active offers</small>
            </div>
          </section>
        </aside>
      </div>

      <section className="cs-feature-row">
        <article className="cs-feature feast">
          <span>🍽️</span>
          <div>
            <small>DISCOVER CAMPUS DEALS</small>
            <h3>Browse Surplus Meals</h3>
            <p>Filter by campus, price, category, and pickup window.</p>
            <button type="button" onClick={() => go("surplus")}>
              Explore surplus →
            </button>
          </div>
        </article>
        <article className="cs-feature exchange">
          <span>✨</span>
          <div>
            <small>PERSONALIZED PICKS</small>
            <h3>Recommended For You</h3>
            <p>Smart meal suggestions matched to your taste and budget.</p>
            <button type="button" onClick={() => go("recommended")}>
              View recommendations →
            </button>
          </div>
        </article>
        <article className="cs-feature sustain">
          <span>🌱</span>
          <div>
            <small>SMALL ACTION, BIG IMPACT</small>
            <h3>Track Orders & Bookings</h3>
            <p>Check pickup status, booking confirmations, and savings.</p>
            <button type="button" onClick={() => go("bookings")}>
              My bookings →
            </button>
          </div>
        </article>
      </section>

      <footer className="cs-footer">
        Swiggy CampusSaver · Good food. Great savings. Less waste.
      </footer>
    </StudentShell>
  );
}
