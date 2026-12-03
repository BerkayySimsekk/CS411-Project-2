import { ModuleStarterView } from "../../../core/components/ModuleStarterView";

export function CoreHrStarterPage() {
  return (
    <ModuleStarterView
      endpoint="/core-hr/starter-summary"
      backendFolder="backend/app/modules/core_hr"
      frontendFolder="frontend/src/modules/core-hr"
    />
  );
}
