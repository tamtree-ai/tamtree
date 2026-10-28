/**
 * Which side-effecting steps an editor run sends for real.
 *
 * resume-plan R9 (D7): sending is a step's own choice, never a flow setting.
 * The run panel's rows compile to `live` (the steps whose row says Send) with
 * `dry_run: true`, and Test step sends its step only when Send is its choice.
 * The session send setting, its presets, the Sends control and the confirm
 * dialog that read this module are gone. What is left is what the graph says
 * about sending: which steps can send, which cannot dry-run, and the canvas's
 * reading of a plan.
 */

import type { PlanStep } from '../lib/flows';
import { isSideEffecting, type NodeManifest } from './types';

/** The steps of a definition that touch the outside world, in its order. */
export function sendingSteps(
  nodes: ReadonlyArray<{ id: string; type: string; params?: Record<string, unknown> }>,
  manifests: ReadonlyMap<string, NodeManifest>,
): string[] {
  return nodes
    .filter((node) => {
      const manifest = manifests.get(node.type);
      return manifest !== undefined && isSideEffecting(manifest, node.params ?? {});
    })
    .map((node) => node.id);
}

/** The side-effecting steps whose node cannot dry-run (D7): left dry, they are
 *  refused before they execute, and the run stops there. */
export function cannotDryRun(
  nodes: ReadonlyArray<{ id: string; type: string; params?: Record<string, unknown> }>,
  manifests: ReadonlyMap<string, NodeManifest>,
): string[] {
  return nodes
    .filter((node) => {
      const manifest = manifests.get(node.type);
      return (
        manifest !== undefined &&
        isSideEffecting(manifest, node.params ?? {}) &&
        !manifest.supports_dry_run
      );
    })
    .map((node) => node.id);
}

/** What the step panel needs from the graph: which steps can send, and which
 *  cannot dry-run (so cannot preview). */
export interface SendPlanSteps {
  sending: string[];
  blocked: string[];
}

export interface PlanPreview {
  /** Every step the run touches; the rest dim. */
  scope: Set<string>;
  forecast: Map<string, 'send' | 'dry' | 'blocked'>;
  placeholderFrom: Map<string, string[]>;
}

/** The canvas's reading of a plan. */
export function previewOf(plan: readonly PlanStep[]): PlanPreview {
  const scope = new Set<string>();
  const forecast = new Map<string, 'send' | 'dry' | 'blocked'>();
  const placeholderFrom = new Map<string, string[]>();
  for (const step of plan) {
    if (step.how === 'skipped') continue;
    scope.add(step.node_id);
    if (step.how === 'run' && step.mode) {
      forecast.set(step.node_id, step.mode === 'live' ? 'send' : step.mode === 'dry_run' ? 'dry' : 'blocked');
    }
    if (step.fed_by_dry_run && step.fed_by_dry_run.length > 0) {
      placeholderFrom.set(step.node_id, step.fed_by_dry_run);
    }
  }
  return { scope, forecast, placeholderFrom };
}
