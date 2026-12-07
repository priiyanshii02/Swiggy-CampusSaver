import { useEffect, useState } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { clearSession, hasValidSession } from "../utils/authSession";

function ProtectedRoute({ children, allowedRoles }) {
  const location = useLocation();
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [checked, setChecked] = useState(false);

  const roleKey = allowedRoles.join("|");

  useEffect(() => {
    const checkAuth = () => {
      const roles = roleKey.split("|").filter(Boolean);
      const valid = hasValidSession(roles);
      if (!valid && localStorage.getItem("access_token") && !hasValidSession()) {
        clearSession();
      }
      setIsAuthenticated(valid);
      setChecked(true);
    };

    checkAuth();
    window.addEventListener("pageshow", checkAuth);
    return () => {
      window.removeEventListener("pageshow", checkAuth);
    };
  }, [location.key, roleKey]);

  if (!checked) return null;

  if (!isAuthenticated) {
    return (
      <Navigate
        to="/login"
        replace
        state={{ from: `${location.pathname}${location.search}` }}
      />
    );
  }

  return children;
}

export default ProtectedRoute;
