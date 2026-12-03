interface EasyHrmLogoProps {
  /** 'banner' = horizontal logo + EasyHRM wordmark; 'compact' = icon mark only; 'emblem' = large stacked mark for login right side */
  variant?: "banner" | "compact" | "emblem";
  /** Smoothly hides wordmark without unmounting or shifting the 40px emblem */
  hideText?: boolean;
  className?: string;
}

function EmblemMark({ size = 40 }: { size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 64 64"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
      className="shrink-0"
    >
      {/* Warm Orange Sun Core */}
      <circle cx="32" cy="21" r="9.5" fill="url(#easyhrm_orange_grad)" />
      {/* Signature OrangeHRM-inspired sweeping people/sun arc */}
      <path
        d="M11 38.5C15.5 29.5 24.2 26 32 26C39.8 26 48.5 29.5 53 38.5C47.4 34.4 40.1 32.2 32 32.2C23.9 32.2 16.6 34.4 11 38.5Z"
        fill="#FF7B1D"
      />
      {/* Signature #76BC21 Green secondary leaf/horizon swoop */}
      <path
        d="M14 44.5C20.5 51.8 30.8 55 41.8 52.2C47.5 50.8 52.2 47.4 55 43C48.5 46.8 40.3 48.3 31.8 47.5C24.8 46.8 18.7 45.8 14 44.5Z"
        fill="#76BC21"
      />
      <path
        d="M9.5 41.5C16.8 45.8 25.8 47.2 35.5 45.2C26.5 44.2 18.2 42.2 9.5 41.5Z"
        fill="#8FD13B"
      />
      <defs>
        <linearGradient
          id="easyhrm_orange_grad"
          x1="22.5"
          y1="11.5"
          x2="41.5"
          y2="30.5"
          gradientUnits="userSpaceOnUse"
        >
          <stop stopColor="#FF920B" />
          <stop offset="1" stopColor="#F35C17" />
        </linearGradient>
      </defs>
    </svg>
  );
}

export function EasyHrmLogo({
  variant = "banner",
  hideText = false,
  className = "",
}: EasyHrmLogoProps) {
  if (variant === "compact") {
    return (
      <div className={`inline-flex items-center justify-center ${className}`}>
        <EmblemMark size={40} />
      </div>
    );
  }

  if (variant === "emblem") {
    return (
      <div
        className={`flex flex-col items-center justify-center select-none ${className}`}
      >
        <EmblemMark size={84} />
        <div className="mt-1.5 text-2xl font-extrabold tracking-tight leading-none">
          <span className="text-[#FF7B1D]">Easy</span>
          <span className="text-[#76BC21]">HRM</span>
        </div>
      </div>
    );
  }

  return (
    <div
      className={`inline-flex items-center gap-3 whitespace-nowrap select-none ${className}`}
    >
      <EmblemMark size={40} />
      <div
        className={`flex flex-col whitespace-nowrap leading-none transition-opacity duration-150 ${
          hideText ? "pointer-events-none opacity-0" : "opacity-100"
        }`}
      >
        <div className="whitespace-nowrap text-[22px] font-extrabold tracking-tight">
          <span className="text-[#FF7B1D]">Easy</span>
          <span className="text-[#76BC21]">HRM</span>
        </div>
        <span className="mt-0.5 whitespace-nowrap text-[10px] font-semibold uppercase tracking-widest text-[#64728C]">
          People Platform
        </span>
      </div>
    </div>
  );
}
