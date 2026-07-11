import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export function Navbar() {
  const { token, user, logout } = useAuth();
  const navigate = useNavigate();

  function handleLogout() {
    logout();
    navigate("/login");
  }

  return (
    <nav className="flex items-center justify-between border-b border-slate-200 bg-white px-6 py-4">
      <Link to="/" className="text-lg font-semibold text-slate-900">
        EasyEnglish
      </Link>
      {token && (
        <div className="flex items-center gap-4 text-sm">
          {user && <span className="text-slate-500">{user.email}</span>}
          <Link to="/settings" className="text-slate-600 hover:text-brand-600">
            Settings
          </Link>
          <button
            onClick={handleLogout}
            className="rounded-md bg-slate-100 px-3 py-1.5 text-slate-700 hover:bg-slate-200"
          >
            Log out
          </button>
        </div>
      )}
    </nav>
  );
}
