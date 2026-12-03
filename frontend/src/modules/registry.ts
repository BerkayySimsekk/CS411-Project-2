import type { ModuleManifest } from "../core/types";
import { coreHrModule } from "./core-hr";
import { talentModule } from "./talent";
import { analyticsModule } from "./analytics";
import { aiAutomationModule } from "./ai-automation";

export const REGISTERED_MODULES: ModuleManifest[] = [
  coreHrModule,
  talentModule,
  analyticsModule,
  aiAutomationModule,
];
