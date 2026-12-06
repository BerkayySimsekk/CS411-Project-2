import { apiFetch } from "../../core/api/client";
import type { EmployeeLearningProfile } from "./types";

interface CareerPosition {
  id: number;
  title: string;
  department: string;
}

export interface CareerPath {
  id: number;
  source: CareerPosition;
  target: CareerPosition;
  description: string | null;
}

interface CareerPathInput {
  source_position_id: number;
  target_position_id: number;
  description: string | null;
}

const base = "/talent/career";

export const careerPathsApi = {
  myPaths: () => apiFetch<{ position: CareerPosition | null; paths: CareerPath[] }>(`${base}/my-paths`),
  requirements: (pathId: number) =>
    apiFetch<EmployeeLearningProfile["requirements"]>(`${base}/my-paths/${pathId}/requirements`),
  list: () => apiFetch<CareerPath[]>(`${base}/paths`),
  create: (body: CareerPathInput) => apiFetch<CareerPath>(`${base}/paths`, {
    method: "POST", body: JSON.stringify(body),
  }),
};
