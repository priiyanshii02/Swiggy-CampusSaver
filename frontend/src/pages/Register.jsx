import { useState } from "react";
import { Link } from "react-router-dom";
import { registerUser } from "../services/api";
import { validateRegistration } from "../utils/registrationValidation";

function Register() {
  const [form, setForm] = useState({ full_name: "", email: "", phone: "", password: "", confirmPassword: "" });
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [loading, setLoading] = useState(false);

  const update = (event) => {
    const { name, value } = event.target;
    setForm((current) => ({ ...current, [name]: value }));
    setError("");
    setSuccess("");
  };

  const submit = async (event) => {
    event.preventDefault();
    setError("");
    setSuccess("");
    const validationError = validateRegistration(form);
    if (validationError) {
      setError(validationError);
      return;
    }

    setLoading(true);
    try {
      const user = await registerUser({
        full_name: form.full_name.trim(),
        email: form.email.trim(),
        phone: form.phone.trim() || null,
        password: form.password,
      });
      setSuccess(`Student account created for ${user.full_name}. You can now log in.`);
      setForm((current) => ({ ...current, password: "", confirmPassword: "" }));
    } catch (requestError) {
      setError(requestError.message || "Registration failed. Please try again.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <main className="flex min-h-screen items-center justify-center bg-orange-50 px-4 py-8">
      <section className="w-full max-w-lg rounded-2xl bg-white p-6 shadow-lg sm:p-9">
        <Link to="/" className="text-sm font-semibold text-orange-700 hover:text-orange-800">← CampusSaver home</Link>
        <p className="mt-6 text-center text-sm font-bold uppercase tracking-widest text-orange-600">Swiggy CampusSaver</p>
        <h1 className="mt-2 text-center text-3xl font-bold text-slate-900">Create your student account</h1>
        <p className="mt-2 text-center text-sm text-slate-600">Public registration is for students. Restaurant and event organizer access is managed separately.</p>

        <form onSubmit={submit} className="mt-7 space-y-4" noValidate>
          <label className="block text-sm font-medium text-slate-700" htmlFor="full_name">Full name
            <input id="full_name" name="full_name" value={form.full_name} onChange={update} autoComplete="name" required minLength={2} maxLength={100} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2.5 focus:border-orange-500 focus:outline-none" />
          </label>
          <label className="block text-sm font-medium text-slate-700" htmlFor="email">Email
            <input id="email" name="email" type="email" value={form.email} onChange={update} autoComplete="email" required className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2.5 focus:border-orange-500 focus:outline-none" />
          </label>
          <label className="block text-sm font-medium text-slate-700" htmlFor="phone">Phone (optional)
            <input id="phone" name="phone" type="tel" inputMode="numeric" value={form.phone} onChange={update} autoComplete="tel" pattern="[0-9]{7,15}" className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2.5 focus:border-orange-500 focus:outline-none" />
          </label>
          <label className="block text-sm font-medium text-slate-700" htmlFor="password">Password
            <input id="password" name="password" type="password" value={form.password} onChange={update} autoComplete="new-password" required minLength={8} maxLength={128} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2.5 focus:border-orange-500 focus:outline-none" aria-describedby="password-help" />
            <span id="password-help" className="mt-1 block text-xs font-normal text-slate-500">At least 8 characters, with uppercase, lowercase, and a number.</span>
          </label>
          <label className="block text-sm font-medium text-slate-700" htmlFor="confirmPassword">Confirm password
            <input id="confirmPassword" name="confirmPassword" type="password" value={form.confirmPassword} onChange={update} autoComplete="new-password" required className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2.5 focus:border-orange-500 focus:outline-none" />
          </label>
          {error && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-800">{error}</p>}
          {success && (
            <div role="status" className="rounded-lg bg-green-50 p-3 text-sm text-green-800 flex flex-wrap items-center justify-between gap-2">
              <span>{success}</span>
              <Link to="/login" className="font-bold underline hover:text-green-900">
                Continue to Login →
              </Link>
            </div>
          )}
          <button type="submit" disabled={loading} className="w-full rounded-lg bg-orange-600 py-3 font-semibold text-white hover:bg-orange-700 disabled:cursor-wait disabled:opacity-60">
            {loading ? "Creating account…" : "Register as a student"}
          </button>
        </form>

        <p className="mt-6 text-center text-sm text-slate-600">Already have an account? <Link to="/login" className="font-semibold text-orange-700 hover:text-orange-800">Login</Link></p>
      </section>
    </main>
  );
}

export default Register;
