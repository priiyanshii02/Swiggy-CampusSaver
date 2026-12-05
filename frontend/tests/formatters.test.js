import test from "node:test";
import assert from "node:assert/strict";
import { formatDateOnly, formatMoney, formatQuantity, formatRatioPercent, pickupWindowIsValid } from "../src/utils/formatters.js";
import { canApplyPricingRecommendation, chartSeriesSegments, datasetSourceLabel, hasChartValue, recommendationScoreLabel } from "../src/utils/aiPresentation.js";
import { studentRegistrationPayload, validateRegistration } from "../src/utils/registrationValidation.js";

test("display formatters preserve unavailable values and ratios", () => {
  assert.equal(formatRatioPercent(0.25), "25.0%");
  assert.equal(formatRatioPercent(null), "Unavailable");
  assert.equal(formatMoney("bad"), "Unavailable");
  assert.equal(formatQuantity(4), "4");
  assert.equal(formatDateOnly(null), "Date unavailable");
});

test("pickup window requires a current date and ordered times", () => {
  assert.equal(pickupWindowIsValid("2026-12-06", "09:00", "10:00", "2026-12-05"), true);
  assert.equal(pickupWindowIsValid("2026-12-04", "09:00", "10:00", "2026-12-05"), false);
  assert.equal(pickupWindowIsValid("2026-12-06", "10:00", "09:00", "2026-12-05"), false);
  assert.equal(pickupWindowIsValid("2026-12-06", "", "10:00", "2026-12-05"), false);
});

test("pickup date display preserves the date-only campus calendar value", () => {
  assert.match(formatDateOnly("2026-12-05"), /5/);
  assert.equal(formatDateOnly("not-a-date"), "Date unavailable");
});

test("chart parsing keeps null periods missing rather than turning them into zero", () => {
  assert.equal(hasChartValue(null), false);
  assert.equal(hasChartValue(undefined), false);
  assert.equal(hasChartValue(""), false);
  assert.equal(hasChartValue(0), true);
  assert.equal(hasChartValue("2.5"), true);
  const rows = [{ value: 1 }, { value: null }, { value: 3 }];
  assert.deepEqual(chartSeriesSegments(rows, "value", (i) => i, (v) => v), ["0,1", "2,3"]);
});

test("ranking scores display as ranks rather than probabilities", () => {
  assert.equal(recommendationScoreLabel(82.45), "Rank 82.5");
  assert.equal(recommendationScoreLabel(101), "Rank unavailable");
});

test("pricing can only be applied when the advisory suggestion is available and non-increasing", () => {
  const recommendation = { available: true, advisory_only: true, regular_price: "100.00", current_discounted_price: "75.00", recommended_discounted_price: "60.00" };
  assert.equal(canApplyPricingRecommendation(recommendation), true);
  assert.equal(canApplyPricingRecommendation({ ...recommendation, available: false }), false);
  assert.equal(canApplyPricingRecommendation({ ...recommendation, advisory_only: false }), false);
  assert.equal(canApplyPricingRecommendation({ ...recommendation, recommended_discounted_price: "80.00" }), false);
  assert.equal(canApplyPricingRecommendation({ ...recommendation, recommended_discounted_price: "110.00" }), false);
});

test("source labels explicitly distinguish synthetic demonstration data", () => {
  assert.equal(datasetSourceLabel("synthetic"), "Synthetic demo");
  assert.equal(datasetSourceLabel("actual"), "Actual data");
  assert.equal(datasetSourceLabel("actual", true), "Synthetic demo");
  assert.equal(datasetSourceLabel(null), "Source unavailable");
});

test("registration validates backend password and contact requirements", () => {
  const valid = { full_name: "Campus Student", email: "student@example.test", phone: "9876543210", password: "Campus123", confirmPassword: "Campus123" };
  assert.equal(validateRegistration(valid), "");
  assert.match(validateRegistration({ ...valid, full_name: "A" }), /full name/i);
  assert.match(validateRegistration({ ...valid, email: "invalid" }), /email/i);
  assert.match(validateRegistration({ ...valid, phone: "123abc" }), /digits/i);
  assert.match(validateRegistration({ ...valid, password: "lowercase1" }), /uppercase/i);
  assert.match(validateRegistration({ ...valid, confirmPassword: "Different123" }), /do not match/i);
});

test("public registration payload cannot request a privileged role", () => {
  const payload = studentRegistrationPayload({ full_name: "Campus Student", email: "student@example.test", phone: "", password: "Campus123", role: "admin" });
  assert.deepEqual(payload, { full_name: "Campus Student", email: "student@example.test", phone: null, password: "Campus123" });
  assert.equal("role" in payload, false);
});
