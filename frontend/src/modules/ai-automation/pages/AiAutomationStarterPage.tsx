import { ModuleStarterView } from "../../../core/components/ModuleStarterView";

export function AiAutomationStarterPage() {
  return (
    <ModuleStarterView
      endpoint="/ai/starter-summary"
      backendFolder="backend/app/modules/ai_automation"
      frontendFolder="frontend/src/modules/ai-automation"
    />
  );
}
