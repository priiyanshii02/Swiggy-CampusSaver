
import { useEffect, useState } from "react";
import { Navigate, useLocation } from "react-router-dom";

function ProtectedRoute({ children, allowedRoles }) {
  const location = useLocation();
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [checked, setChecked] = useState(false);

  const roleKey = allowedRoles.join("|");

  useEffect(() => {
    const checkAuth = () => {
      const token = localStorage.getItem("access_token");

      let user = null;

      try {
        user = JSON.parse(localStorage.getItem("user") || "null");
      } catch {
        user = null;
      }

      const valid = Boolean(
        token && user && roleKey.split("|").includes(user.role)
      );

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
    return <Navigate to="/login" replace />;
  }

  return children;
}

export default ProtectedRoute;
