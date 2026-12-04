import { Printer, X } from "lucide-react";
import type { PayrollRecordItem } from "../types";
import { formatCurrency, StatusBadge } from "./StatusBadge";

interface PayslipModalProps {
  record: PayrollRecordItem | null;
  onClose: () => void;
}

export function PayslipModal({ record, onClose }: PayslipModalProps) {
  if (!record) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#38455D]/40 p-4 backdrop-blur-[1px]">
      <div className="w-full max-w-xl rounded-[24px] bg-white p-6 shadow-2xl">
        <div className="flex items-start justify-between gap-4">
          <div>
            <div className="flex items-center gap-2">
              <span className="rounded-full bg-[#FFF3E8] px-3 py-0.5 text-xs font-extrabold text-[#FF7B1D]">
                Pay Period {record.pay_period}
              </span>
              <StatusBadge value={record.status} />
            </div>
            <h2 className="mt-2 text-lg font-extrabold text-[#38455D]">
              Itemized Payslip — {record.employee_name}
            </h2>
            <p className="text-xs font-semibold text-[#64728C]">
              {record.employee_code} · {record.position_title} · {record.department_name}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-full p-1.5 text-[#64728C] hover:bg-[#F6F5FB] hover:text-[#38455D]"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <hr className="my-4 border-[#E8EAEF]" />

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div className="rounded-2xl bg-[#F6F5FB] p-4">
            <h3 className="text-xs font-extrabold uppercase tracking-wider text-[#64728C]">
              Earnings
            </h3>
            <dl className="mt-3 space-y-2 text-xs">
              <div className="flex justify-between">
                <dt className="font-semibold text-[#64728C]">Monthly Base Pay</dt>
                <dd className="font-bold text-[#38455D]">{formatCurrency(record.base_pay)}</dd>
              </div>
              <div className="flex justify-between">
                <dt className="font-semibold text-[#64728C]">Overtime Pay (1.5x)</dt>
                <dd className="font-bold text-[#38455D]">{formatCurrency(record.overtime_pay)}</dd>
              </div>
              <div className="flex justify-between">
                <dt className="font-semibold text-[#64728C]">Bonus</dt>
                <dd className="font-bold text-[#38455D]">{formatCurrency(record.bonus)}</dd>
              </div>
              <div className="flex justify-between border-t border-[#E8EAEF] pt-2">
                <dt className="font-extrabold text-[#38455D]">Gross Pay</dt>
                <dd className="font-extrabold text-[#38455D]">
                  {formatCurrency(record.gross_pay)}
                </dd>
              </div>
            </dl>
          </div>

          <div className="rounded-2xl bg-[#FFF9F4] p-4">
            <h3 className="text-xs font-extrabold uppercase tracking-wider text-[#64728C]">
              Statutory &amp; Benefit Deductions
            </h3>
            <dl className="mt-3 space-y-2 text-xs">
              <div className="flex justify-between">
                <dt className="font-semibold text-[#64728C]">Income Tax Withheld</dt>
                <dd className="font-bold text-[#D9430E]">-{formatCurrency(record.tax_withheld)}</dd>
              </div>
              <div className="flex justify-between">
                <dt className="font-semibold text-[#64728C]">Social Security (6.2%)</dt>
                <dd className="font-bold text-[#D9430E]">
                  -{formatCurrency(record.social_security)}
                </dd>
              </div>
              <div className="flex justify-between">
                <dt className="font-semibold text-[#64728C]">Benefit Contributions</dt>
                <dd className="font-bold text-[#D9430E]">
                  -{formatCurrency(record.benefit_deductions)}
                </dd>
              </div>
              <div className="flex justify-between border-t border-[#F6DEC9] pt-2">
                <dt className="font-extrabold text-[#38455D]">Total Deductions</dt>
                <dd className="font-extrabold text-[#D9430E]">
                  -{formatCurrency(record.deductions)}
                </dd>
              </div>
            </dl>
          </div>
        </div>

        <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-[#F1F9E8] px-5 py-4">
          <div>
            <div className="text-[11px] font-bold uppercase tracking-wider text-[#5B9814]">
              Net Disbursed Amount (Paid {record.paid_date})
            </div>
            <div className="mt-0.5 text-2xl font-extrabold text-[#38455D]">
              {formatCurrency(record.net_pay)}
            </div>
          </div>
          <div className="text-right text-xs font-semibold text-[#5B9814]">
            Employer Benefit Cost: {formatCurrency(record.employer_benefit_cost)}
          </div>
        </div>

        <div className="mt-5 flex items-center justify-end gap-2">
          <button
            type="button"
            onClick={() => window.print()}
            className="inline-flex items-center gap-1.5 rounded-full border border-[#D8DCE6] px-4 py-2 text-xs font-bold text-[#38455D] hover:bg-[#F6F5FB]"
          >
            <Printer className="h-3.5 w-3.5" />
            Print Payslip
          </button>
          <button type="button" onClick={onClose} className="hrm-btn-main py-2 text-xs">
            Close
          </button>
        </div>
      </div>
    </div>
  );
}
