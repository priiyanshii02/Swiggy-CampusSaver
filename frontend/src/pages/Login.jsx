import { useEffect, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { loginUser } from "../services/api";
import LoginExperience from "../components/LoginExperience";
import {
  getDashboardPath,
  getStoredUser,
  hasValidSession,
} from "../utils/authSession";

function Login() {
  const navigate = useNavigate();
  const location = useLocation();
  const searchParams = new URLSearchParams(location.search);
  const sessionExpired = searchParams.get("expired") === "1";

  const [message, setMessage] = useState(
    sessionExpired ? "Your session expired. Please log in again." : "",
  );
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (hasValidSession()) {
      const user = getStoredUser();
      const destination = getDashboardPath(user?.role);
      if (destination && destination !== "/") {
        navigate(destination, { replace: true });
      }
    }
  }, [navigate]);

  const handleLogin = async (email, password) => {
    setMessage("");
    setLoading(true);

    try {
      const data = await loginUser(email.trim(), password);

      localStorage.setItem("access_token", data.access_token);
      localStorage.setItem("user", JSON.stringify(data.user));

      const dashboard = getDashboardPath(data.user.role);
      const requestedFrom = location.state?.from;
      const canUseFrom =
        typeof requestedFrom === "string" &&
        requestedFrom.startsWith("/") &&
        !requestedFrom.startsWith("/login") &&
        (data.user.role === "student"
          ? requestedFrom.startsWith("/student-")
          : data.user.role === "admin"
            ? requestedFrom.startsWith("/admin")
            : data.user.role === "restaurant_partner"
              ? requestedFrom.startsWith("/restaurant")
              : data.user.role === "event_organizer"
                ? requestedFrom.startsWith("/event")
                : false);

      if (canUseFrom) {
        navigate(requestedFrom, { replace: true });
      } else if (dashboard !== "/") {
        navigate(dashboard, { replace: true });
      } else {
        setMessage("Your dashboard is not available yet.");
      }
    } catch (error) {
      setMessage(error.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <LoginExperience
      onLogin={handleLogin}
      onRegister={() => navigate("/register")}
      onClearError={() => setMessage("")}
      loading={loading}
      error={message}
    />
  );
}

export default Login;
