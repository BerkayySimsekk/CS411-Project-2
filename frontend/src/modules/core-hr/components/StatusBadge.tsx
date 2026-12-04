const TONE_MAP: Record<string, string> = {
  ACTIVE: "bg-[#F1F9E8] text-[#5B9814]",
  APPROVED: "bg-[#F1F9E8] text-[#5B9814]",
  PAID: "bg-[#F1F9E8] text-[#5B9814]",
  PRESENT: "bg-[#F1F9E8] text-[#5B9814]",
  FINALIZED: "bg-[#F1F9E8] text-[#5B9814]",
  REMOTE: "bg-[#E0F2FE] text-[#0284C7]",
  HYBRID: "bg-[#FFF3E8] text-[#FF7B1D]",
  ONSITE: "bg-[#F6F5FB] text-[#64728C]",
  PENDING: "bg-[#FEF3C7] text-[#B45309]",
  DRAFT: "bg-[#FEF3C7] text-[#B45309]",
  PREVIEW: "bg-[#E0F2FE] text-[#0284C7]",
  ON_LEAVE: "bg-[#FEF3C7] text-[#B45309]",
  ONBOARDING: "bg-[#E0F2FE] text-[#0284C7]",
  REHIRE: "bg-[#F1F9E8] text-[#5B9814]",
  REJECTED: "bg-[#FEE2E2] text-[#B91C1C]",
  CANCELLED: "bg-[#F3F4F6] text-[#64728C]",
  SUSPENDED: "bg-[#F3F4F6] text-[#64728C]",
  TERMINATED: "bg-[#FEE2E2] text-[#B91C1C]",
  ABSENT: "bg-[#FEE2E2] text-[#B91C1C]",
  EXPIRED: "bg-[#F3F4F6] text-[#64728C]",
  RENEWED: "bg-[#E0F2FE] text-[#0284C7]",
};

export function StatusBadge({ value }: { value: string }) {
  const tone = TONE_MAP[value.toUpperCase()] ?? "bg-[#F6F5FB] text-[#38455D]";
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-[11px] font-extrabold tracking-wide ${tone}`}
    >
      {value.replace(/_/g, " ")}
    </span>
  );
}

export function formatCurrency(amount: number | null | undefined): string {
  if (amount === null || amount === undefined) return "—";
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 2,
  }).format(amount);
}
