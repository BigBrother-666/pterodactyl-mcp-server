from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

ScheduleId = Annotated[int, Field(ge=1, description="面板计划的数字 ID")]
TaskId = Annotated[int, Field(ge=1, description="计划内任务的数字 ID")]


class Schedule(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=191, description="计划名称")
    minute: str = Field(default="*", description="Cron 分钟表达式")
    hour: str = Field(default="*", description="Cron 小时表达式")
    day_of_month: str = Field(default="*", description="Cron 每月日期")
    month: str = Field(default="*", description="Cron 月份")
    day_of_week: str = Field(default="*", description="Cron 星期")
    is_active: bool = Field(default=False, description="是否立即启用，默认关闭")
    only_when_online: bool = Field(default=True, description="仅在服务器在线时执行")


class Task(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["power", "command", "backup"] = Field(
        description="任务类型，电源、控制台命令或备份"
    )
    payload: str = Field(
        max_length=512,
        pattern=r"^[^\r\n]*$",
        description="电源动作、单行命令或备份排除项",
    )
    time_offset: int = Field(
        default=0, ge=0, le=900, description="相对上个任务的延迟秒数"
    )
    continue_on_failure: bool = Field(
        default=False, description="任务失败后是否继续执行后续任务"
    )


ScheduleInput = Annotated[
    Schedule, Field(description="完整计划配置，未指定的字段采用默认值")
]
TaskInput = Annotated[Task, Field(description="任务动作、内容及延迟配置")]
