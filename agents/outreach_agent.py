"""
Outreach Agent
==============
The agent definition and the `generate_outreach()` task are copied from the Colab notebook
(the final, reusable version of the outreach logic). The subject/body split uses the
notebook's original regex first, with a few extra fallbacks because the LLM does not always
format "Subject:" exactly the same way.
"""
import re

from crewai import Agent, Task, Crew

from agents.llm import get_llm


def build_outreach_agent():
    return Agent(
        role="Personalized Outreach Specialist",
        goal="Write a highly personalized and natural outreach email based only on the business research provided.",
        backstory="""
    You are an expert B2B outreach specialist for an AI automation company.
    You study the business research carefully and write short, human,
    personalized emails. You never make up facts, never use generic spam,
    and only mention AI opportunities that are supported by the research.
    """,
        verbose=True,
        llm=get_llm(),
    )


def generate_outreach(business_profile, research_result):
    """Returns the raw outreach text (Subject + Email Body)."""
    outreach_agent = build_outreach_agent()

    task = Task(
        description=f"""
        Using this business profile:

        {business_profile}

        And this research:

        {research_result}

        Write a short, highly personalized cold outreach email.

        Requirements:
        - Mention the business naturally.
        - Use only facts supported by the research.
        - Mention 1 specific observation.
        - Suggest ONE relevant AI/automation opportunity.
        - Explain the benefit briefly.
        - Keep it human and concise.
        - Do not invent the contact person's name.
        - Include Subject and Email Body.
        """,
        expected_output="""
        Subject:
        Email Body:
        """,
        agent=outreach_agent,
    )

    crew = Crew(
        agents=[outreach_agent],
        tasks=[task],
        verbose=False,
    )

    # Notebook returned `crew.kickoff_async()`; synchronous kickoff() gives the same result.
    return str(crew.kickoff())


# ---------------------------------------------------------------------------
# Subject / body split (notebook logic + fallbacks)
# ---------------------------------------------------------------------------
_SUBJECT_FALLBACK_RE = re.compile(
    r"^[\s*#>_-]*subject\s*(?:\*\*)?\s*:\s*(?:\*\*)?\s*(.+?)\s*$", re.I | re.M
)
_BODY_LABEL_RE = re.compile(
    r"^\s*[*#_>-]*\s*(?:email\s+)?body\s*[*_]*\s*:\s*[*_]*\s*", re.I
)


def parse_email(outreach_text):
    """Return (subject, body) from the outreach agent output."""
    outreach_text = (outreach_text or "").strip()

    # --- original notebook logic ------------------------------------------------
    subject_match = re.search(r"\*\*Subject:\*\*\s*(.*)", outreach_text)
    if subject_match:
        subject = subject_match.group(1).strip()
        body = re.sub(r"\*\*Subject:\*\*\s*.*?\n+", "", outreach_text, count=1).strip()
    else:
        # --- fallback for "Subject: ..." / "**Subject**: ..." ----------------------
        m = _SUBJECT_FALLBACK_RE.search(outreach_text)
        if m:
            subject = m.group(1).strip()
            body = (outreach_text[: m.start()] + outreach_text[m.end():]).strip()
        else:
            subject, body = "", outreach_text

    body = _BODY_LABEL_RE.sub("", body, count=1).strip()
    body = body.strip("-").strip()          # stray markdown rule (---)
    body = body.replace("**", "")           # emails are sent as plain text
    subject = subject.replace("**", "").strip().strip("\"")
    return subject, body
