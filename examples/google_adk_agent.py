"""Give a Google ADK agent the passbook skill.

SkillToolset lets the agent discover and load the skill on demand. Without a
code executor the agent draws the block by hand from the template in SKILL.md.
Needs google-adk and a Gemini API key. Docs: https://adk.dev/skills/
"""
import pathlib

from google.adk import Agent
from google.adk.skills import load_skill_from_dir
from google.adk.tools import skill_toolset

passbook = load_skill_from_dir(pathlib.Path(__file__).parent.parent / "skills" / "passbook")

root_agent = Agent(
    model="gemini-flash-latest",
    name="assistant",
    instruction="Help the user. When they ask about token usage, use the passbook skill with the google weights.",
    tools=[skill_toolset.SkillToolset(skills=[passbook])],
)
