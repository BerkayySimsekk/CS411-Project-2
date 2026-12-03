import { useState, type FormEvent } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { AlertCircle, KeyRound, Sparkles, User } from "lucide-react";
import { useAuth } from "../auth/AuthContext";
import { EasyHrmLogo } from "../components/EasyHrmLogo";
import type { Role } from "../types";

const PERSONA_PILL_STYLES: Record<Role, string> = {
  EMPLOYEE: "bg-white text-[#64728C] ring-[#D8DCE6]",
  MANAGER: "bg-[#FFF3E8] text-[#FF7B1D] ring-[#FFD8B8]",
  HR_ADMIN: "bg-[#F1F9E8] text-[#5B9814] ring-[#CBE8A8]",
};

export function LoginPage() {
  const { user, login, demoPersonas, switchDemoPersona } = useAuth();
  const navigate = useNavigate();

  const [email, setEmail] = useState("marcus.vance@enterprise-hrm.local");
  const [password, setPassword] = useState("Password123!");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  if (user) {
    return <Navigate to="/" replace />;
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await login(email, password);
      navigate("/", { replace: true });
    } catch (err) {
      setError((err as Error).message || "Invalid credentials.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleQuickPersonaLogin(userId: number) {
    setError(null);
    setSubmitting(true);
    try {
      await switchDemoPersona(userId);
      navigate("/", { replace: true });
    } catch (err) {
      setError((err as Error).message || "Demo switch failed.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="relative flex min-h-screen w-full items-center overflow-hidden bg-[#F6F5FB] md:bg-[#FF7B1D]">
      {/* Desktop OrangeHRM Curved White Wave Blob (exact path from OrangeHRM blob.svg) */}
      <svg
        viewBox="0 0 560 400"
        preserveAspectRatio="none"
        aria-hidden="true"
        className="pointer-events-none absolute inset-y-0 left-0 hidden h-full w-[80%] lg:w-[78%] md:block"
      >
        <path
          d="M560 200c0 76.835-34.459 146.924-91.128 200H0V0h468.872C525.541 53.076 560 123.165 560 200z"
          fill="#FFFFFF"
        />
      </svg>

      {/* Mobile Bottom-Left Orange Blob Accent */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -bottom-28 -left-24 h-72 w-72 rounded-full bg-[#FF7B1D]/90 md:hidden"
      />

      {/* Left Login Container (matches .orangehrm-login-container) */}
      <div className="relative z-10 flex w-full justify-center px-5 py-8 md:w-[78%] md:px-12 lg:px-20">
        <div className="w-full max-w-[460px]">
          {/* Top Floating White Branding Card (.orangehrm-login-branding) */}
          <div className="mx-auto mb-6 flex justify-center rounded-2xl bg-white px-8 py-4 shadow-[0_16px_35px_0_rgba(0,0,0,0.08)]">
            <EasyHrmLogo variant="banner" />
          </div>

          {/* Login Form Slot (white card on mobile, clean seamless surface on desktop wave) */}
          <div className="rounded-2xl bg-white px-6 py-7 shadow-[0_5px_20px_-2px_rgba(56,69,93,0.07)] md:bg-transparent md:px-2 md:py-2 md:shadow-none">
            <h1 className="text-center text-[22px] font-extrabold tracking-tight text-[#38455D]">
              Login
            </h1>

            {error && (
              <div className="mt-4 flex items-center gap-2 rounded-xl border border-[#F35C17]/30 bg-[#FFF3E8] px-4 py-3 text-xs font-bold text-[#D9430E]">
                <AlertCircle className="h-4 w-4 shrink-0" />
                <span>{error}</span>
              </div>
            )}

            <form onSubmit={handleSubmit} className="mt-5 space-y-4">
              <div>
                <label className="mb-1.5 flex items-center gap-1.5 text-xs font-bold text-[#64728C]">
                  <User className="h-3.5 w-3.5 text-[#64728C]" />
                  <span>Username / Work Email</span>
                </label>
                <input
                  type="email"
                  required
                  placeholder="Email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="oxd-input"
                />
              </div>

              <div>
                <label className="mb-1.5 flex items-center gap-1.5 text-xs font-bold text-[#64728C]">
                  <KeyRound className="h-3.5 w-3.5 text-[#64728C]" />
                  <span>Password</span>
                </label>
                <input
                  type="password"
                  required
                  placeholder="Password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="oxd-input"
                />
              </div>

              <div className="pt-2">
                <button
                  type="submit"
                  disabled={submitting}
                  className="oxd-btn-main w-full py-3 text-[14px]"
                >
                  {submitting ? "Signing in..." : "Login"}
                </button>
              </div>
            </form>

            {/* 1-Click Seeded Demo Personas (OXD Demo Sheet Style) */}
            {demoPersonas.length > 0 && (
              <div className="mt-6 rounded-2xl bg-[#F6F5FB] p-4 ring-1 ring-[#E8EAEF]">
                <div className="flex items-center justify-between">
                  <span className="inline-flex items-center gap-1.5 text-xs font-extrabold text-[#38455D]">
                    <Sparkles className="h-3.5 w-3.5 text-[#FF7B1D]" />
                    1-Click Seeded Demo Personas
                  </span>
                  <span className="font-mono text-[11px] font-semibold text-[#64728C]">
                    pw: Password123!
                  </span>
                </div>

                <div className="mt-3 grid grid-cols-1 gap-2">
                  {demoPersonas.map((p) => (
                    <button
                      key={p.user_id}
                      type="button"
                      disabled={submitting}
                      onClick={() => void handleQuickPersonaLogin(p.user_id)}
                      className="group flex items-center justify-between rounded-xl border border-[#E8EAEF] bg-white px-3.5 py-2.5 text-left transition hover:border-[#FF7B1D] hover:bg-[#FFF9F4] disabled:opacity-50"
                    >
                      <div className="min-w-0 pr-2">
                        <div className="truncate text-xs font-extrabold text-[#38455D] group-hover:text-[#FF7B1D]">
                          {p.full_name}
                        </div>
                        <div className="truncate text-[11px] font-semibold text-[#64728C]">
                          {p.job_title ?? p.email}
                        </div>
                      </div>
                      <span
                        className={`shrink-0 rounded-full px-2.5 py-0.5 text-[10px] font-extrabold ring-1 ring-inset ${PERSONA_PILL_STYLES[p.role]}`}
                      >
                        {p.role}
                      </span>
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Right Circular Emblem Badge on Orange Backdrop (.orangehrm-login-logo) */}
      <div className="pointer-events-none absolute right-[8%] z-10 hidden rounded-full bg-[#FFFDFB] p-8 shadow-2xl xl:right-[11%] md:flex">
        <EasyHrmLogo variant="emblem" />
      </div>
    </div>
  );
}
