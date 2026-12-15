"""学习计划接口：生成候选计划（规则/模型）、确认计划、调整计划。"""

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.planning import config as plan_ai_config
from app.planning import generator as plan_ai_generator
from app.service import plan_service, task_service

router = APIRouter(prefix="/api/plans", tags=["plan"])


class GenerateIn(BaseModel):
    course_id: int
    available_minutes: int | None = Field(None, ge=1, le=600, description="每天可用时间，缺省使用考试目标中的设置")
    start_date: str | None = Field(None, description="开始日期，缺省从今天开始")


class TaskIn(BaseModel):
    point_id: int | None = None
    title: str = Field(..., min_length=1, max_length=50)
    date: str
    minutes: int = Field(..., ge=10, le=300)


class ConfirmIn(BaseModel):
    course_id: int
    tasks: list[TaskIn]
    overwrite_confirmed: bool = Field(False, description="覆盖已有正式计划时必须显式确认为 true")


class AdjustIn(BaseModel):
    course_id: int


class GenerateAIIn(BaseModel):
    course_id: int
    available_minutes: int | None = Field(None, ge=1, le=600, description="每天可用时间，缺省使用考试目标中的设置")
    start_date: str | None = Field(None, description="开始日期，缺省从今天开始")
    save: bool = Field(False, description="是否同时保存为候选计划（draft）")


@router.post("/generate")
def generate(payload: GenerateIn):
    return plan_service.generate_plan(payload.course_id, payload.available_minutes, payload.start_date)


@router.post("/generate-ai")
def generate_ai(payload: GenerateAIIn):
    """实验7核心AI能力：模型生成计划，经过程序约束检查，失败时自动降级。"""
    return plan_ai_generator.generate(
        payload.course_id,
        version=plan_ai_config.PROMPT_VERSION,
        available_minutes=payload.available_minutes,
        start_date=payload.start_date,
        save=payload.save,
    )


@router.get("/overwrite-preview")
def overwrite_preview(course_id: int):
    """确认保存前查询课程是否已有正式计划及受影响任务，用于界面二次确认展示。"""
    return plan_service.overwrite_preview(course_id)


@router.post("/confirm")
def confirm(payload: ConfirmIn):
    return plan_service.confirm_plan(
        payload.course_id,
        [t.model_dump() for t in payload.tasks],
        overwrite_confirmed=payload.overwrite_confirmed,
    )


@router.get("/current")
def current(course_id: int):
    return plan_service.current_plan(course_id)


@router.post("/adjust")
def adjust(payload: AdjustIn):
    return task_service.adjust_plan(payload.course_id)
