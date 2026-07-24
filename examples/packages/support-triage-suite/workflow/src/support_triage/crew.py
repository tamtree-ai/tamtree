"""The triage crew: a lead agent that reads the product knowledge base, looks up
orders through the `orders` MCP tool, and delegates hard cases to an escalations
member.

The crew flow only references the lead `Agent` by id; the agent's own resource
(``template/agents/triage-lead.yaml``) is what wires the knowledge slot
``product-docs``, the MCP slot ``orders``, and the delegate member
``escalations``. Those slots are declared in ``template/template.yaml`` and bound
by the importer at install — the crew code names nothing environment-specific.
"""

from tamtree_authoring import Crew


def build() -> Crew:
    crew = Crew("triage-crew")
    crew.agent("triage-lead", name="lead")
    return crew
