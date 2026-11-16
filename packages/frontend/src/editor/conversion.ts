/**
 * Type conversion & guided composition (crew-canvas Task 3.2). A workflow's
 * pipeline-vs-crew choice is made up front; this module makes a wrong choice
 * escapable without losing work (CV1, DoD-6).
 *
 * Two honest paths, decided by `conversionEligibility`:
 *   - `trivial`  — the flow is still starter-shaped, so switching type just
 *                  swaps in the opposite starter definition (non-lossy).
 *   - `compose_only` — the flow has real work; a populated pipeline cannot
 *                  meaningfully "become" a crew. The honest move is composition:
 *                  build a NEW flow that runs the original as a part
 *                  (crew-as-a-step / pipeline-as-a-tool), leaving it untouched.
 *
 * Pure (React-free, no I/O) so the rule and the generated definitions are unit
 * tested directly (U27); the UI wires save/create/navigate around it.
 */

import { newNodeInstance } from './convert';
import type { FlowDefinition, NodeManifest } from './types';

export const MANUAL_TRIGGER_TYPE = 'tamtree.manual_trigger';
const AGENT_TYPE = 'tamtree.agent';
const CREW_NODE_TYPE = 'tamtree.crew';

type WorkflowKind = FlowDefinition['flow_type'];

export type ConversionEligibility = 'trivial' | 'compose_only';

/** The other kind — the target of a trivial type switch. */
export function oppositeKind(kind: WorkflowKind): WorkflowKind {
  return kind === 'crew' ? 'pipeline' : 'crew';
}

/**
 * Is this definition still starter-shaped (safe to switch type by discarding
 * the lone starter node), or does it carry real work (compose instead)?
 *
 * `trivial` iff there are no connections and either no nodes, or a single node
 * that is this type's starter node:
 *   - pipeline → the Manual Trigger placeholder;
 *   - crew → the Agent lead *with no inline members*. A chosen lead (`agent_id`)
 *     is just a reference to a registry agent that survives the switch, so it
 *     does not count as work; inline members are authored data that would be
 *     lost, so any member makes the flow `compose_only`.
 *
 * Node position is never examined — a moved-but-untouched starter stays trivial.
 */
export function conversionEligibility(definition: FlowDefinition): ConversionEligibility {
  if (definition.connections.length > 0) return 'compose_only';
  if (definition.nodes.length > 1) return 'compose_only';
  if (definition.nodes.length === 0) return 'trivial';

  const [node] = definition.nodes;
  if (definition.flow_type === 'pipeline') {
    return node.type === MANUAL_TRIGGER_TYPE ? 'trivial' : 'compose_only';
  }
  if (node.type !== AGENT_TYPE) return 'compose_only';
  const members = node.params?.members;
  const hasMembers = Array.isArray(members) && members.length > 0;
  return hasMembers ? 'compose_only' : 'trivial';
}

/**
 * Guided composition (crew → pipeline): a fresh pipeline that runs the given
 * crew as one step — Manual Trigger → `tamtree.crew` pre-pointed at the crew.
 * The crew's answer becomes the step's output. The crew must be published for
 * the child loader to resolve it at run time (flowprovider `resolve_published`);
 * the caller gates this on publish state and messages accordingly.
 *
 * Returns `null` if the required node manifests are not loaded yet.
 */
export function pipelineFromCrewDefinition(
  crewFlowId: string,
  manifests: Map<string, NodeManifest>,
): FlowDefinition | null {
  const triggerManifest = manifests.get(MANUAL_TRIGGER_TYPE);
  const crewManifest = manifests.get(CREW_NODE_TYPE);
  if (!triggerManifest || !crewManifest) return null;

  const trigger = newNodeInstance(triggerManifest, { x: 80, y: 160 }, new Set());
  const crew = newNodeInstance(crewManifest, { x: 380, y: 160 }, new Set([trigger.id]));
  crew.params = { ...crew.params, crew_flow_id: crewFlowId };

  return {
    api_version: 'tamtree.dev/v1',
    flow_type: 'pipeline',
    nodes: [trigger, crew],
    connections: [{ from_node: trigger.id, from_port: 'main', to_node: crew.id, to_port: 'main' }],
    nodes_in_order: [trigger.id, crew.id],
  };
}

/**
 * The lead agent for a "use this pipeline from a crew" composition. A crew lead
 * is a registry agent referenced by id (there is no inline-instructions slot on
 * the flow), so composing a pipeline into a crew means creating an agent whose
 * instructions tell it to run the pipeline via the built-in `run_pipeline` tool
 * (available to every lead, no ToolSpec). Returns an `AgentCreate` body subset.
 */
export function pipelineRunnerAgent(
  pipelineName: string,
  pipelineId: string,
): { name: string; instructions: string } {
  return {
    name: `${pipelineName} runner`,
    instructions:
      `You can run the “${pipelineName}” pipeline as a tool. When a task calls for it, ` +
      `call the \`run_pipeline\` tool with flow_id "${pipelineId}" and pass the pipeline's ` +
      `input; it runs as a child workflow and returns its result for you to use.`,
  };
}

/**
 * Guided composition (pipeline → crew): a fresh crew whose lead is the given
 * registry agent (see `pipelineRunnerAgent`). The crew starts as a lone Agent
 * root pointed at the lead — the crew journey's starter shape, plus the lead.
 *
 * Returns `null` if the Agent manifest is not loaded yet.
 */
export function crewFromPipelineDefinition(
  leadAgentId: string,
  manifests: Map<string, NodeManifest>,
): FlowDefinition | null {
  const agentManifest = manifests.get(AGENT_TYPE);
  if (!agentManifest) return null;

  const agent = newNodeInstance(agentManifest, { x: 80, y: 160 }, new Set());
  agent.params = { ...agent.params, agent_id: leadAgentId };

  return {
    api_version: 'tamtree.dev/v1',
    flow_type: 'crew',
    nodes: [agent],
    connections: [],
    nodes_in_order: [agent.id],
  };
}
