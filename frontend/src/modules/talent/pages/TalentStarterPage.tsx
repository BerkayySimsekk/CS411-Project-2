import { ModuleStarterView } from "../../../core/components/ModuleStarterView";

export function TalentStarterPage() {
  return (
    <ModuleStarterView
      endpoint="/talent/starter-summary"
      backendFolder="backend/app/modules/talent"
      frontendFolder="frontend/src/modules/talent"
    />
  );
}
