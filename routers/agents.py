from fastapi import APIRouter, Depends, HTTPException
from typing import List
from app.schemas.agent import AgentCreate, AgentOut
from app.services.agent_service import list_agents, create_agent
from app.routers.deps import get_current_user

router = APIRouter(prefix="/agents", tags=["agents"])

@router.get("", response_model=List[AgentOut])
def fetch_agents(user=Depends(get_current_user)):
    agents = list_agents()
    return [AgentOut(**a) for a in agents]

@router.post("", response_model=dict)
def save_agent(payload: AgentCreate, user=Depends(get_current_user)):
    if not payload.agent_name or not payload.prompt:
        raise HTTPException(status_code=400, detail="agent_name and prompt are required")
    create_agent(payload.agent_name, payload.prompt, payload.image_url or "image_placeholder.png")
    return {"message": "Agent saved successfully"}
