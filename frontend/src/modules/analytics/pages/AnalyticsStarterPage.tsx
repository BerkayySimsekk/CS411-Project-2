import { ModuleStarterView } from "../../../core/components/ModuleStarterView";

export function AnalyticsStarterPage() {
  return (
    <ModuleStarterView
      endpoint="/analytics/starter-summary"
      backendFolder="backend/app/modules/analytics"
      frontendFolder="frontend/src/modules/analytics"
    />
  );
}
