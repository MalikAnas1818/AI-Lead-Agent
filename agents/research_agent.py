"""
Research Agent
==============
Agent role/goal/backstory, task description and expected_output are copied from the
Colab notebook unchanged. They are wrapped in a function only so the same agent can be
run once per lead (the notebook ran it once for a single hard-coded business_profile).
"""
from crewai import Agent, Task, Crew

from agents.llm import get_llm


def build_research_agent():
    return Agent(
        role="Business Research Analyst",
        goal="Analyze a business and identify genuine strengths, weaknesses, missing features, and improvement opportunities.",
        backstory="You are an expert business research analyst who studies businesses carefully. You never invent information and only make observations supported by the provided data.",
        verbose=True,
        llm=get_llm(),
    )


def run_research(business_profile):
    """Returns the research text (`research_result` in the notebook)."""
    research_agent = build_research_agent()

    research_task = Task(
        description=f"""
    Analyze the following business profile carefully:

    {business_profile}

    Identify:
    1. What this business does
    2. Its main services
    3. Its online presence strengths
    4. Missing features or possible weaknesses
    5. Potential AI/automation opportunities
    6. Evidence from the provided data for each important finding

    IMPORTANT:
    - Do not invent information.
    - If something cannot be determined from the data, say "Not enough information".
    - Only recommend an AI solution when there is a reasonable business case.
    """,
        expected_output="""
    A structured business analysis containing:
    - Business Summary
    - Main Services
    - Strengths
    - Missing Features
    - AI/Automation Opportunities
    - Evidence
    """,
        agent=research_agent,
    )

    crew = Crew(
        agents=[research_agent],
        tasks=[research_task],
        verbose=True,
    )

    # Notebook used `await crew.kickoff_async()`; kickoff() is the synchronous equivalent
    # (needed because the dashboard runs the agent in a normal background thread).
    result = crew.kickoff()
    return str(result)
