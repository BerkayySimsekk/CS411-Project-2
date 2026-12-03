from pydantic import BaseModel


class StarterMetric(BaseModel):
    label: str
    value: str
    hint: str


class RoadmapTaskItem(BaseModel):
    spec_id: str
    title: str
    summary: str


class ModuleStarterSummaryOut(BaseModel):
    module_id: str
    module_name: str
    owner_slot: str
    api_prefix: str
    metrics: list[StarterMetric]
    roadmap: list[RoadmapTaskItem]
