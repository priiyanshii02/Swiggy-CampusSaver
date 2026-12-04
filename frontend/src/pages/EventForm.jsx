import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import Navbar from "../components/Navbar";
import { createEvent, getEvent, updateEvent } from "../services/api";

const localDateString = (value) => {
  const dateValue = new Date(value);
  const localOffset = dateValue.getTimezoneOffset() * 60000;
  return new Date(dateValue.getTime() - localOffset).toISOString().slice(0, 10);
};

const emptyForm = () => ({
  event_name: "",
  description: "",
  event_date: localDateString(Date.now() + 86400000),
  start_time: "10:00",
  end_time: "12:00",
  venue: "",
  campus_location: "",
  expected_attendees: "1",
  food_requirements: "",
  dietary_preferences: "",
  special_instructions: "",
  budget: "",
});

const formFromEvent = (event) => ({
  event_name: event.event_name || "",
  description: event.description || "",
  event_date: event.event_date,
  start_time: event.start_time.slice(0, 5),
  end_time: event.end_time.slice(0, 5),
  venue: event.venue || "",
  campus_location: event.campus_location || "",
  expected_attendees: String(event.expected_attendees),
  food_requirements: event.food_requirements || "",
  dietary_preferences: event.dietary_preferences || "",
  special_instructions: event.special_instructions || "",
  budget: String(event.budget ?? ""),
});

function EventForm() {
  const { eventId } = useParams();
  const editing = Boolean(eventId);
  const navigate = useNavigate();
  const [form, setForm] = useState(emptyForm);
  const [today] = useState(() => localDateString(Date.now()));
  const [loading, setLoading] = useState(editing);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!editing) return undefined;
    const controller = new AbortController();
    getEvent(eventId, controller.signal)
      .then((event) => setForm(formFromEvent(event)))
      .catch((requestError) => {
        if (requestError.name !== "AbortError") setError(requestError.message);
      })
      .finally(() => setLoading(false));
    return () => controller.abort();
  }, [editing, eventId]);

  const handleChange = (event) => {
    const { name, value } = event.target;
    setForm((current) => ({ ...current, [name]: value }));
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError("");

    const attendees = Number(form.expected_attendees);
    const budget = Number(form.budget);
    if (!Number.isInteger(attendees) || attendees <= 0) {
      setError("Expected attendees must be a whole number greater than zero.");
      return;
    }
    if (!Number.isFinite(budget) || budget < 0) {
      setError("Enter a valid non-negative budget.");
      return;
    }
    if (form.end_time <= form.start_time) {
      setError("Event end time must be after its start time.");
      return;
    }

    setSaving(true);
    try {
      const payload = {
        ...form,
        expected_attendees: attendees,
        budget: budget.toFixed(2),
      };
      const saved = editing
        ? await updateEvent(eventId, payload)
        : await createEvent(payload);
      navigate(`/events/${saved.id}`, { replace: true });
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="min-h-screen bg-orange-50">
      <Navbar />
      <main className="mx-auto max-w-4xl px-4 py-8 sm:px-6 lg:px-8">
        <Link
          to={editing ? `/events/${eventId}` : "/events"}
          className="text-sm font-semibold text-orange-700 hover:text-orange-800"
        >
          ← {editing ? "Event details" : "My events"}
        </Link>
        <header className="mb-6 mt-5">
          <p className="text-sm font-semibold uppercase tracking-wide text-orange-600">
            Event organizer
          </p>
          <h1 className="mt-1 text-3xl font-bold text-slate-900">
            {editing ? "Edit event" : "Create campus event"}
          </h1>
        </header>

        {loading && <p role="status" className="py-10 text-slate-600">Loading event...</p>}
        {error && <p role="alert" className="mb-5 rounded-xl bg-red-50 p-4 text-red-800">{error}</p>}

        {!loading && (
          <form onSubmit={handleSubmit} className="space-y-5 rounded-2xl bg-white p-5 shadow-sm sm:p-7">
            <div className="grid gap-4 sm:grid-cols-2">
              <label className="space-y-1 text-sm font-medium text-slate-700 sm:col-span-2">
                Event name *
                <input
                  required
                  maxLength={150}
                  name="event_name"
                  value={form.event_name}
                  onChange={handleChange}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2.5"
                />
              </label>
              <label className="space-y-1 text-sm font-medium text-slate-700 sm:col-span-2">
                Description
                <textarea
                  name="description"
                  value={form.description}
                  onChange={handleChange}
                  rows={3}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2.5"
                />
              </label>
              <label className="space-y-1 text-sm font-medium text-slate-700">
                Event date *
                <input
                  required
                  type="date"
                  min={today}
                  name="event_date"
                  value={form.event_date}
                  onChange={handleChange}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2.5"
                />
              </label>
              <div className="grid grid-cols-2 gap-3">
                <label className="space-y-1 text-sm font-medium text-slate-700">
                  Start time *
                  <input
                    required
                    type="time"
                    name="start_time"
                    value={form.start_time}
                    onChange={handleChange}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2.5"
                  />
                </label>
                <label className="space-y-1 text-sm font-medium text-slate-700">
                  End time *
                  <input
                    required
                    type="time"
                    name="end_time"
                    value={form.end_time}
                    onChange={handleChange}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2.5"
                  />
                </label>
              </div>
              <label className="space-y-1 text-sm font-medium text-slate-700">
                Venue *
                <input
                  required
                  maxLength={255}
                  name="venue"
                  value={form.venue}
                  onChange={handleChange}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2.5"
                />
              </label>
              <label className="space-y-1 text-sm font-medium text-slate-700">
                Campus / location *
                <input
                  required
                  maxLength={150}
                  name="campus_location"
                  value={form.campus_location}
                  onChange={handleChange}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2.5"
                />
              </label>
              <label className="space-y-1 text-sm font-medium text-slate-700">
                Expected attendees *
                <input
                  required
                  type="number"
                  min="1"
                  step="1"
                  name="expected_attendees"
                  value={form.expected_attendees}
                  onChange={handleChange}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2.5"
                />
              </label>
              <label className="space-y-1 text-sm font-medium text-slate-700">
                Budget (INR) *
                <input
                  required
                  type="number"
                  min="0"
                  step="0.01"
                  name="budget"
                  value={form.budget}
                  onChange={handleChange}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2.5"
                />
              </label>
              <label className="space-y-1 text-sm font-medium text-slate-700 sm:col-span-2">
                Food requirements *
                <textarea
                  required
                  name="food_requirements"
                  value={form.food_requirements}
                  onChange={handleChange}
                  rows={3}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2.5"
                />
              </label>
              <label className="space-y-1 text-sm font-medium text-slate-700 sm:col-span-2">
                Dietary preferences
                <textarea
                  name="dietary_preferences"
                  value={form.dietary_preferences}
                  onChange={handleChange}
                  rows={2}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2.5"
                />
              </label>
              <label className="space-y-1 text-sm font-medium text-slate-700 sm:col-span-2">
                Special instructions
                <textarea
                  name="special_instructions"
                  value={form.special_instructions}
                  onChange={handleChange}
                  rows={2}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2.5"
                />
              </label>
            </div>
            <div className="flex flex-wrap justify-end gap-3 border-t border-slate-100 pt-4">
              <Link
                to={editing ? `/events/${eventId}` : "/events"}
                className="rounded-lg border border-slate-300 px-4 py-2.5 font-semibold text-slate-700 hover:bg-slate-50"
              >
                Cancel
              </Link>
              <button
                type="submit"
                disabled={saving}
                className="rounded-lg bg-orange-600 px-5 py-2.5 font-semibold text-white hover:bg-orange-700 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {saving ? "Saving..." : editing ? "Save changes" : "Create event"}
              </button>
            </div>
          </form>
        )}
      </main>
    </div>
  );
}

export default EventForm;
