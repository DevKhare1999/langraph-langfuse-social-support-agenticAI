from pydantic import BaseModel
from typing import List, Dict

class ChatTurn(BaseModel):
    role: str  # "user" or "assistant"
    content: str

class ChatRequest(BaseModel):
    applicant_id: int
    history: List[ChatTurn] = []
    question: str
