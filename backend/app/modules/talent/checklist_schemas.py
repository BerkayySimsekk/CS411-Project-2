from pydantic import BaseModel, Field


class ChecklistItemOut(BaseModel):
    id: int
    title: str
    status: str
    sort_order: int
    can_complete: bool = False


class ChecklistTaskOut(BaseModel):
    id: int
    owner_group: str
    title: str
    status: str
    assignee_employee_id: int | None = None
    assignee_name: str | None = None
    can_complete: bool = False
    items: list[ChecklistItemOut] = Field(default_factory=list)


class ChecklistOut(BaseModel):
    id: int
    employee_id: int
    employee_name: str
    employee_code: str
    department_name: str
    status: str
    tasks: list[ChecklistTaskOut] = Field(default_factory=list)


class ChecklistPage(BaseModel):
    items: list[ChecklistOut]
    total: int
