
import { useNavigate } from "react-router-dom";

function Navbar() {
  const navigate = useNavigate();

  const handleLogout = () => {
    localStorage.removeItem("access_token");
    localStorage.removeItem("user");

    navigate("/login", { replace: true });
  };

  return (
    <nav className="flex items-center justify-between bg-white px-8 py-5 shadow">
      <h1 className="text-2xl font-bold text-orange-600">
        Swiggy CampusSaver
      </h1>

      <button
        onClick={handleLogout}
        className="rounded-lg bg-orange-500 px-5 py-2 font-semibold text-white hover:bg-orange-600"
      >
        Logout
      </button>
    </nav>
  );
}

export default Navbar;
