export const hasChartValue = (value) =>
  value !== null && value !== undefined && value !== "" && Number.isFinite(Number(value));

export const chartSeriesSegments = (rows, key, x, y) => {
  const segments = [];
  let current = [];
  rows.forEach((row, index) => {
    if (hasChartValue(row[key])) current.push(`${x(index)},${y(Number(row[key]))}`);
    else if (current.length) {
      segments.push(current.join(" "));
      current = [];
    }
  });
  if (current.length) segments.push(current.join(" "));
  return segments;
};

export const recommendationScoreLabel = (score) => {
  const value = Number(score);
  return Number.isFinite(value) && value >= 0 && value <= 100
    ? `Rank ${value.toFixed(1)}`
    : "Rank unavailable";
};

export const canApplyPricingRecommendation = (recommendation) => {
  if (!recommendation || recommendation.available !== true || recommendation.advisory_only !== true) return false;
  const regular = Number(recommendation.regular_price);
  const current = Number(recommendation.current_discounted_price);
  const suggested = Number(recommendation.recommended_discounted_price);
  return Number.isFinite(regular) && Number.isFinite(current) && Number.isFinite(suggested)
    && regular >= 0 && current >= 0 && suggested >= 0
    && suggested <= current && suggested <= regular;
};

export const datasetSourceLabel = (source, demonstrationOnly = false) =>
  source === "synthetic" || demonstrationOnly === true
    ? "Synthetic demo"
    : source === "actual" ? "Actual data" : "Source unavailable";
