import type { ReactNode } from "react";
import type { LucideIcon } from "lucide-react";
import { ArrowRight } from "lucide-react";
import { Link } from "react-router-dom";

/**
 * Shared layout for the Workspace Home summary strips (one per module), matching
 * the Core HR "Today's Shift" strip: status on the left, up to three inline
 * metrics in the middle, and a primary action plus a secondary link on the right.
 */

export type StripTone = "neutral" | "orange" | "green" | "red";

export interface StripMetric {
  label: string;
  value: ReactNode;
  tone?: StripTone;
}

export interface StripLink {
  label: string;
  to: string;
  state?: unknown;
}

interface HomeStripProps {
  icon: LucideIcon;
  title: string;
  pill?: { label: string; tone: StripTone };
  subtitle?: ReactNode;
  /** Optional content between the status block and the metrics (e.g. an input). */
  children?: ReactNode;
  metrics?: StripMetric[];
  /** Shown instead of the metrics when there is nothing to report yet. */
  empty?: { message: string; link?: StripLink };
  primary?: StripLink & { icon?: LucideIcon };
  secondary?: StripLink;
}

const PILL_TONES: Record<StripTone, { pill: string; dot: string; icon: string }> = {
  neutral: { pill: "bg-[#F6F5FB] text-[#64728C]", dot: "bg-[#9AA5B8]", icon: "bg-[#F6F5FB] text-[#64728C]" },
  orange: { pill: "bg-[#FFF3E8] text-[#FF7B1D]", dot: "bg-[#FF7B1D]", icon: "bg-[#FFF3E8] text-[#FF7B1D]" },
  green: { pill: "bg-[#F1F9E8] text-[#5B9814]", dot: "bg-[#76BC21]", icon: "bg-[#F1F9E8] text-[#5B9814]" },
  red: { pill: "bg-[#FDECEC] text-[#D03B3B]", dot: "bg-[#E04848]", icon: "bg-[#FDECEC] text-[#D03B3B]" },
};

const VALUE_TONES: Record<StripTone, string> = {
  neutral: "text-[#38455D]",
  orange: "text-[#FF7B1D]",
  green: "text-[#5B9814]",
  red: "text-[#D03B3B]",
};

export function HomeStripLoading({ label }: { label: string }) {
  return (
    <div className="hrm-card px-6 py-5 text-xs font-semibold text-[#64728C]">
      Loading {label}...
    </div>
  );
}

export function HomeStrip({
  icon: Icon,
  title,
  pill,
  subtitle,
  children,
  metrics = [],
  empty,
  primary,
  secondary,
}: HomeStripProps) {
  const tone = PILL_TONES[pill?.tone ?? "neutral"];
  const PrimaryIcon = primary?.icon;

  return (
    <div className="hrm-card px-6 py-4">
      <div className="flex flex-col justify-between gap-4 lg:flex-row lg:flex-wrap lg:items-center">
        {/* Left: status */}
        <div className="flex min-w-0 items-center gap-3.5 lg:w-[220px] lg:shrink-0">
          <span className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-full ${tone.icon}`}>
            <Icon className="h-5 w-5" />
          </span>
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-sm font-extrabold text-[#38455D]">{title}</span>
              {pill && (
                <span
                  className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[10px] font-extrabold ${tone.pill}`}
                >
                  <span className={`h-1.5 w-1.5 rounded-full ${tone.dot}`} />
                  {pill.label}
                </span>
              )}
            </div>
            {subtitle && (
              <div className="mt-0.5 truncate text-xs font-semibold text-[#64728C]">{subtitle}</div>
            )}
          </div>
        </div>

        {children && <div className="min-w-0 lg:min-w-[200px] lg:max-w-[340px] lg:flex-1">{children}</div>}

        {/* Center: metrics or empty message */}
        {empty ? (
          <div className="flex flex-wrap items-center gap-x-2 gap-y-1 border-y border-[#E8EAEF] py-3 text-xs font-semibold text-[#64728C] lg:flex-1 lg:border-y-0 lg:border-l lg:py-0 lg:pl-6">
            <span>{empty.message}</span>
            {empty.link && (
              <Link
                to={empty.link.to}
                state={empty.link.state}
                className="inline-flex items-center gap-1 font-extrabold text-[#FF7B1D] hover:underline"
              >
                {empty.link.label}
                <ArrowRight className="h-3 w-3" />
              </Link>
            )}
          </div>
        ) : (
          metrics.length > 0 && (
            <div
              className="grid shrink-0 divide-x divide-[#E8EAEF] border-y border-[#E8EAEF] py-3 lg:border-y-0 lg:py-0"
              style={{ gridTemplateColumns: `repeat(${metrics.length}, auto)` }}
            >
              {metrics.map((metric) => (
                <div
                  key={metric.label}
                  className="min-w-0 px-4 first:pl-0 lg:px-6 lg:first:border-l lg:first:border-[#E8EAEF] lg:first:pl-6"
                >
                  <div className="whitespace-nowrap text-[10px] font-bold uppercase tracking-wider text-[#64728C]">
                    {metric.label}
                  </div>
                  <div
                    className={`mt-0.5 whitespace-nowrap text-base font-extrabold ${VALUE_TONES[metric.tone ?? "neutral"]}`}
                  >
                    {metric.value}
                  </div>
                </div>
              ))}
            </div>
          )
        )}

        {/* Right: actions */}
        {(primary || secondary) && (
          <div className="flex shrink-0 items-center justify-end gap-3">
            {primary && (
              <Link to={primary.to} state={primary.state} className="hrm-btn-secondary px-5 py-2 text-xs">
                {PrimaryIcon && <PrimaryIcon className="h-3.5 w-3.5" />}
                {primary.label}
              </Link>
            )}
            {secondary && (
              <Link
                to={secondary.to}
                state={secondary.state}
                className="inline-flex items-center gap-1.5 whitespace-nowrap rounded-full bg-[#FFF3E8] px-4 py-2 text-xs font-extrabold text-[#FF7B1D] transition hover:bg-[#FF7B1D] hover:text-white"
              >
                {secondary.label}
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
