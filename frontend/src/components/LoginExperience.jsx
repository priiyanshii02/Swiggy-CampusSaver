import { useEffect, useState } from "react";
import "./LoginExperience.css";

const foodImages = [
  {
    url: "https://images.unsplash.com/photo-1563379091339-03246963d96c?w=600",
    name: "Delicious Biryani",
    offer: "Student favourite",
  },
  {
    url: "https://images.unsplash.com/photo-1568901346375-23c9450c58cd?w=600",
    name: "Classic Burger",
    offer: "Great deals",
  },
  {
    url: "https://images.unsplash.com/photo-1589301760014-d929f3979dbc?w=600",
    name: "Fresh Dosa",
    offer: "Tasty & affordable",
  },
  {
    url: "https://images.unsplash.com/photo-1546069901-ba9599a7e63c?w=600",
    name: "Fresh Food Bowl",
    offer: "Save more",
  },
];

export default function LoginExperience({
  onLogin,
  onRegister,
  onClearError,
  loading = false,
  error = "",
}) {
  const [showLogin, setShowLogin] = useState(true);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);

  useEffect(() => {
    if (!showLogin) return undefined;
    const onKeyDown = (event) => {
      if (event.key === "Escape") setShowLogin(false);
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [showLogin]);

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (!onLogin) {
      return;
    }
    await onLogin(email, password);
  };

  return (
    <div className="cs-page">
      <nav className="cs-navbar">
        <div className="cs-logo">
          <span className="cs-logo-icon">S</span>
          <span>CampusSaver</span>
        </div>

        <div className="cs-nav-links">
          <a href="#home">Home</a>
          <a href="#about">About Us</a>
          <button type="button" onClick={() => setShowLogin(true)}>Login</button>
        </div>
      </nav>

      <main className="cs-hero" id="home">
        <section className="cs-hero-content">
          <span className="cs-tag">FOOD RESCUE • CAMPUS COMMUNITY</span>
          <h1>Cravings met.<br /><span>Food waste cut.</span></h1>
          <p>
            Discover delicious meals, enjoy student-friendly prices and help
            make food waste a thing of the past.
          </p>
          <button
            className="cs-explore-btn"
            type="button"
            onClick={() => setShowLogin(true)}
          >
            Explore CampusSaver →
          </button>

          <div className="cs-stats">
            <div><strong>Save</strong><span>More money</span></div>
            <div><strong>Waste</strong><span>Less food</span></div>
            <div><strong>Enjoy</strong><span>Great meals</span></div>
          </div>
        </section>

        <section className="cs-food-grid" aria-label="Food highlights">
          {foodImages.map((food, index) => (
            <div className={`cs-food-card card-${index + 1}`} key={food.name}>
              <img src={food.url} alt={food.name} />
              <div className="cs-food-label">
                <strong>{food.name}</strong>
                <span>{food.offer}</span>
              </div>
            </div>
          ))}
        </section>
      </main>

      <section className="cs-bottom" id="about">
        <h2>Good food deserves a second chance.</h2>
        <p>
          Connecting restaurants, students and campus communities to reduce
          food waste.
        </p>
      </section>

      {showLogin && (
        <div
          className="cs-overlay"
          onClick={(event) => {
            if (event.target === event.currentTarget) setShowLogin(false);
          }}
        >
          <div
            className="cs-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="cs-login-title"
          >
            <button
              className="cs-close"
              type="button"
              onClick={() => setShowLogin(false)}
              aria-label="Close login"
            >
              ×
            </button>

            <div className="cs-modal-brand">
              <div className="cs-brand-circle">S</div>
              <span>SWIGGY <b>CAMPUSSAVER</b></span>
            </div>

            <div className="cs-welcome">
              <h2 id="cs-login-title">Welcome back!</h2>
              <p>Login to discover your favourite meals.</p>
            </div>

            <form onSubmit={handleSubmit}>
              <label htmlFor="cs-email">Email address</label>
              <input
                id="cs-email"
                type="email"
                placeholder="Enter your email"
                value={email}
                onChange={(event) => {
                  setEmail(event.target.value);
                  onClearError?.();
                }}
                autoComplete="username"
                required
              />

              <label htmlFor="cs-password">Password</label>
              <div className="cs-password-wrap">
                <input
                  id="cs-password"
                  type={showPassword ? "text" : "password"}
                  placeholder="Enter your password"
                  value={password}
                  onChange={(event) => {
                    setPassword(event.target.value);
                    onClearError?.();
                  }}
                  autoComplete="current-password"
                  required
                />
                <button
                  type="button"
                  className="cs-toggle-pw"
                  onClick={() => setShowPassword((prev) => !prev)}
                  aria-label={showPassword ? "Hide password" : "Show password"}
                >
                  {showPassword ? "Hide" : "Show"}
                </button>
              </div>

              {error && <p className="cs-error" role="alert">{error}</p>}

              <button className="cs-login-btn" type="submit" disabled={loading}>
                {loading ? "Logging in..." : "LOGIN"}
              </button>
            </form>

            <div className="cs-register">
              New to CampusSaver?
              <button
                type="button"
                onClick={() => {
                  setShowLogin(false);
                  onRegister?.();
                }}
              >
                Create an account
              </button>
            </div>

            <div className="cs-modal-footer">
              GOOD FOOD • GREAT DEALS • LESS WASTE
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
