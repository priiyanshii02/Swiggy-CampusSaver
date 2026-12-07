import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";

import StudentDashboardView from "../components/StudentDashboard";
import {
  getStudentCategories,
  getStudentListings,
  getStudentOrders,
} from "../services/api";
import { formatDateOnly } from "../utils/formatters";

const CATEGORY_META = {
  meals: { name: "Meals", emoji: "🍛" },
  snacks: { name: "Snacks", emoji: "🥟" },
  beverages: { name: "Beverages", emoji: "🥤" },
  desserts: { name: "Desserts", emoji: "🍰" },
  bakery: { name: "Bakery", emoji: "🥐" },
  produce: { name: "Produce", emoji: "🍎" },
  other: { name: "Other", emoji: "🍱" },
};

const formatPickupWindow = (item) => {
  if (!item?.pickup_start_time || !item?.pickup_end_time) {
    return "Check pickup time";
  }
  const timeRange = `${String(item.pickup_start_time).slice(0, 5)}–${String(item.pickup_end_time).slice(0, 5)}`;
  if (item.pickup_date) {
    return `${formatDateOnly(item.pickup_date)} · ${timeRange}`;
  }
  return timeRange;
};

const mapListingToMeal = (listing) => ({
  ...listing,
  id: listing.id,
  name: listing.food_name,
  image_url: listing.image_url,
  category: listing.category,
  restaurant_name: listing.restaurant_name,
  campus_location: listing.campus_location || listing.location,
  discounted_price: listing.discounted_price,
  original_price: listing.regular_price,
  pickup_window: formatPickupWindow(listing),
  available_quantity: listing.available_quantity,
  is_available: listing.availability_status === "available",
});

function StudentDashboard() {
  const navigate = useNavigate();
  const [dashboard, setDashboard] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    const controller = new AbortController();

    Promise.all([
      getStudentListings(
        { page: 1, page_size: 48, sort_by: "discount_desc", available_only: true },
        controller.signal,
      ),
      getStudentListings(
        { page: 1, page_size: 48, sort_by: "newest", available_only: true },
        controller.signal,
      ),
      getStudentListings(
        { page: 1, page_size: 48, available_only: false },
        controller.signal,
      ).catch(() => ({ items: [] })),
      getStudentCategories(controller.signal),
      getStudentOrders({ page: 1, page_size: 100 }, controller.signal).catch(() => []),
    ])
      .then(([offersRes, recentRes, allListingsRes, categoryRes, ordersRes]) => {
        const hotDeals = (offersRes?.items || []).map(mapListingToMeal);
        const recentMeals = (recentRes?.items || []).map(mapListingToMeal);

        const seen = new Set();
        const combined = [];
        for (const item of [...hotDeals, ...recentMeals]) {
          if (!seen.has(item.id)) {
            seen.add(item.id);
            combined.push(item);
          }
        }

        const campuses = Array.from(
          new Set(
            combined
              .map((m) => m.campus_location)
              .filter((loc) => typeof loc === "string" && loc.trim().length > 0),
          ),
        ).sort();

        const apiCategories = (categoryRes?.categories || []).map((key) => ({
          id: key,
          name: CATEGORY_META[key]?.name || key,
          emoji: CATEGORY_META[key]?.emoji || "🍽️",
        }));

        const orderList = Array.isArray(ordersRes)
          ? ordersRes
          : ordersRes?.items || [];

        const listingById = new Map(
          (allListingsRes?.items || [])
            .map(mapListingToMeal)
            .concat(combined)
            .map((m) => [m.id, m]),
        );

        const nonCancelledOrders = orderList.filter(
          (order) => order.status !== "cancelled" && order.status !== "no_show",
        );

        const totalSavings = nonCancelledOrders.reduce((sum, order) => {
          const matched = listingById.get(order.listing_id);
          const qty = Math.max(Number(order.quantity) || 1, 1);
          const unitPrice = Number(
            order.unit_price ?? Number(order.total_amount || 0) / qty,
          );
          const regular = Number(matched?.regular_price ?? unitPrice);
          const savedPerUnit = Math.max(0, regular - unitPrice);
          return sum + savedPerUnit * qty;
        }, 0);

        const activeOrders = orderList.filter((order) =>
          ["pending", "confirmed", "ready_for_pickup"].includes(order.status),
        );
        const activeOrder = activeOrders[0] || null;
        const upcomingPickup = activeOrder
          ? {
              id: activeOrder.id,
              name: activeOrder.food_name,
              status: activeOrder.status,
              image_url:
                activeOrder.image_url ||
                listingById.get(activeOrder.listing_id)?.image_url ||
                "",
              pickup_window: formatPickupWindow(activeOrder),
            }
          : null;

        setDashboard({
          meals: combined,
          hotDeals,
          recentMeals,
          campuses,
          activeOrders,
          categories: apiCategories.length ? apiCategories : undefined,
          stats: {
            totalSavings: Math.round(totalSavings),
            completedOrders: nonCancelledOrders.length,
            availableMeals: combined.reduce(
              (sum, item) => sum + (Number(item.available_quantity) || 0),
              0,
            ),
            activeOffers: recentRes?.total ?? combined.length,
          },
          upcomingPickup,
        });
      })
      .catch((requestError) => {
        if (requestError.name !== "AbortError") {
          setError(requestError.message);
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });

    return () => controller.abort();
  }, [reloadKey]);

  const handleNavigate = (key) => {
    const routeMap = {
      home: "/student-dashboard",
      surplus: "/student-discovery",
      recommended: "/student-recommendations",
      orders: "/student-orders",
      bookings: "/student-bookings",
    };
    navigate(routeMap[key] || "/student-discovery");
  };

  return (
    <StudentDashboardView
      meals={dashboard?.meals || []}
      hotDeals={dashboard?.hotDeals}
      recentMeals={dashboard?.recentMeals}
      categories={dashboard?.categories}
      campuses={dashboard?.campuses || []}
      activeOrders={dashboard?.activeOrders || []}
      stats={dashboard?.stats || {}}
      upcomingPickup={dashboard?.upcomingPickup}
      onBookMeal={(meal) => navigate(`/student-listings/${meal.id}`)}
      onNavigate={handleNavigate}
      onViewOrders={() => navigate("/student-orders")}
      onOpenOrder={(orderId) => navigate(`/student-orders/${orderId}`)}
      onSearch={(query) =>
        navigate(
          query.trim()
            ? `/student-discovery?q=${encodeURIComponent(query.trim())}`
            : "/student-discovery",
        )
      }
      onViewAllMeals={(campus) =>
        navigate(
          campus
            ? `/student-discovery?location=${encodeURIComponent(campus)}`
            : "/student-discovery",
        )
      }
      activeNav="home"
      loading={loading}
      error={error}
      onRetry={() => {
        setError("");
        setLoading(true);
        setReloadKey((current) => current + 1);
      }}
    />
  );
}

export default StudentDashboard;
