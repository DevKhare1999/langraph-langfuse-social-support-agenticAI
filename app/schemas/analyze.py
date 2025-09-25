from pydantic import BaseModel, AnyHttpUrl

class AnalyzeIn(BaseModel):
    url: AnyHttpUrl

class AnalyzeOut(BaseModel):
    name: str | None
    price: str | float | None
    description: str | None
