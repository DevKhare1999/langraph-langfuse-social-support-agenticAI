from pydantic import BaseModel, HttpUrl
from typing import Optional, List

class AgentCreate(BaseModel):
    agent_name: str
    prompt: str
    image_url: Optional[str] = "image_placeholder.png"

class AgentOut(BaseModel):
    agent_name: str
    prompt: str
    image_url: Optional[str]
