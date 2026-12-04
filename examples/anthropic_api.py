"""Upload passbook to the Claude API and call it from the Messages API.

Skills run in the code execution container, so the request carries the code
execution tool, and the script renders the block there. Needs the anthropic SDK
and ANTHROPIC_API_KEY. Custom skills are shared across the API workspace.
Docs: https://platform.claude.com/docs/en/build-with-claude/skills-guide
"""
import anthropic
from anthropic.lib import files_from_dir

client = anthropic.Anthropic()

# Once per version. Re-uploads go to client.skills.versions.create(skill_id=..., files=...).
skill = client.skills.create(files=files_from_dir("skills/passbook"))

response = client.messages.create(
    model="claude-opus-5-5",
    max_tokens=4096,
    container={"skills": [{"type": "custom", "skill_id": skill.id, "version": "latest"}]},
    tools=[{"type": "code_execution_20250825", "name": "code_execution"}],
    messages=[{"role": "user", "content": "Summarize this paragraph, then run passbook: ..."}],
)
for block in response.content:
    if block.type == "text":
        print(block.text)

# The API reports real usage on every response. To render a measured block from it,
# pass response.usage into scripts/passbook.py render (see render_from_usage.py).
