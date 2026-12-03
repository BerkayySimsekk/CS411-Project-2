import type { ReactNode } from "react";
import { Link, Navigate, useLocation } from "react-router-dom";
import { ShieldAlert } from "lucide-react";
import { useAuth } from "./AuthContext";
import type { Role } from "../types";

interface ProtectedRouteProps {
  children: ReactNode;
  allowedRoles?: Role[];
}

export function ProtectedRoute({ children, allowedRoles }: ProtectedRouteProps) {
  const { user, isLoading } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#F6F5FB]">
        <div className="flex items-center gap-3 text-sm font-bold text-[#64728C]">
          <span className="h-5 w-5 animate-spin rounded-full border-2 border-[#FF7B1D] border-t-transparent" />
          Loading EasyHRM...
        </div>
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  if (allowedRoles && !allowedRoles.includes(user.role)) {
    return (
      <div className="mx-auto max-w-xl py-14">
        <div className="oxd-card p-8">
          <div className="mb-4 inline-flex h-11 w-11 items-center justify-center rounded-full bg-[#FFF3E8] text-[#FF7B1D]">
            <ShieldAlert className="h-6 w-6" />
          </div>
          <h2 className="text-lg font-extrabold text-[#38455D]">
            Role Access Restricted
          </h2>
          <hr className="my-3.5 border-[#E8EAEF]" />
          <p className="text-sm font-semibold leading-relaxed text-[#64728C]">
            Your active account (
            <span className="font-extrabold text-[#38455D]">{user.full_name}</span>{" "}
            ·{" "}
            <code className="rounded-full bg-[#F6F5FB] px-2.5 py-0.5 text-xs font-extrabold text-[#38455D]">
              {user.role}
            </code>
            ) does not have permission to view this module. Allowed roles:{" "}
            <span className="font-extrabold text-[#FF7B1D]">
              {allowedRoles.join(", ")}
            </span>
            .
          </p>
          <div className="mt-6 flex items-center gap-3">
            <Link to="/" className="oxd-btn-main">
              Return to Dashboard
            </Link>
          </div>
        </div>
      </div>
    );
  }

  return <>{children}</>;
}
