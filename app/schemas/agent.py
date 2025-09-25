from typing import List, Dict, Any, TypedDict

class AgentState(TypedDict, total=False):
    question: str             # user/system prompt for the run
    applicant: Dict[str, Any]
    system_ctx: Dict[str, Any]
    plan: List[str]
    scratchpad: List[Dict[str, str]]
    answer: str
    critiques: List[str]
    config: Dict[str, Any]