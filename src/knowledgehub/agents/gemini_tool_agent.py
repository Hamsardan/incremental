import json
import time
import logging

from langchain_core.tools import tool
from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from knowledgehub.config.settings import settings
from knowledgehub.schemas.tools import ClaimRequest, CoverageRequest, EstimateRequest
from knowledgehub.tools.claims import get_claim_details
from knowledgehub.tools.policy import lookup_policy_coverage
from knowledgehub.tools.estimates import calculate_repair_estimate
from langchain_core.output_parsers import StrOutputParser


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("tools")

llm = ChatGoogleGenerativeAI(model=settings.chat_model)

PROMPT = (
    "You are a claims assistant. "
    "When a claim ID is given, call claim_details first. "
    "Use the returned claim facts (policy number, incident date, damage type, "
    "vehicle type, severity) as inputs for the other tools. Never invent values. "
    "If a tool returns an error, report it. "
    "Label every assessment as preliminary and subject to human review."
    "Only state facts supported by tool results. "
    "Do not invent explanations for estimate differences. "
    "Do not claim to have checked policy or SOP documents unless their "
    "actual passages were retrieved. "
    "Clearly identify information that requires further verification."  
)


@tool
def claim_details(claim_id: str) -> str:
    """Get claim facts for a claim ID. Call this first when a claim ID is mentioned."""
    ClaimRequest(claim_id=claim_id)
    return json.dumps(get_claim_details(claim_id))


@tool
def policy_coverage(policy_number: str, incident_date: str, damage_type: str) -> str:
    """Check coverage using the policy number, incident date and damage type."""
    CoverageRequest(
        policy_number=policy_number,
        incident_date=incident_date,
        damage_type=damage_type,
    )
    return json.dumps(lookup_policy_coverage(policy_number, incident_date, damage_type))


@tool
def repair_estimate(damage_type: str, vehicle_type: str, severity: str) -> str:
    """Calculate an indicative repair estimate from the rate card."""
    EstimateRequest(
        damage_type=damage_type,
        vehicle_type=vehicle_type,
        severity=severity,
    )
    return json.dumps(calculate_repair_estimate(damage_type, vehicle_type, severity))


TOOLS = [claim_details, policy_coverage, repair_estimate]
TOOLS_BY_NAME = {t.name: t for t in TOOLS}
llm_with_tools = llm.bind_tools(TOOLS)


def run_tool(tool_call):
    name = tool_call["name"]
    start = time.perf_counter()

    selected_tool = TOOLS_BY_NAME.get(name)

    if selected_tool is None:
        result = {"error_code": "TOOL_NOT_FOUND"}
    else:
        try:
            result = json.loads(selected_tool.invoke(tool_call["args"]))
        except ValueError:
            result = {"error_code": "INVALID_ARGUMENTS"}

    error_code = result.get("error_code")

    logger.info(
        "tool=%s status=%s duration=%.3fs error_code=%s",
        name,
        "failed" if error_code else "success",
        time.perf_counter() - start,
        error_code,
    )

    return result

def review_claim(question: str):
    messages = [
        SystemMessage(content=PROMPT),
        HumanMessage(content=question),
    ]

    for _ in range(5):
        response = llm_with_tools.invoke(messages)
        messages.append(response)

        if not response.tool_calls:
            return {"answer": StrOutputParser().invoke(response.text)}

        for tool_call in response.tool_calls:
            result = run_tool(tool_call)
            messages.append(
                ToolMessage(content=json.dumps(result), tool_call_id=tool_call["id"])
            )

    return {"answer": "Stopped: too many tool calls."}