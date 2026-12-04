"""Give a Mistral Agents SDK agent the passbook skill.

The sandbox environment lets the agent run scripts/passbook.py.
Docs: https://docs.mistral.ai/studio/agents/capabilities/skills
"""
from pathlib import Path

from mistralai.agents import agents

SKILLS = Path(__file__).parent.parent / "skills"

agent = agents.Agent(
    model="mistral-large-4",
    name="assistant",
    environment=agents.MistralSandbox(),
    skills=[agents.LocalSkillBundle.from_directory(SKILLS / "passbook")],
)
