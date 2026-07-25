/**
 * Trust Centre shared layer (T6). Detector plain-language stays owned by
 * `lib/guardrails.ts` (GP-D1); this file only adds what's specific to hosting
 * policies and guardrails on one page: which "your rules" group a detector's
 * row sorts into, the enforcement copy (TC-D3), and the dry-run preview
 * client (T2's `POST /api/policies/preview`, wired up in the wizard's
 * "test it" step, T18).
 */

import { api } from './api';
import type { PolicyEnforcement } from './policies';

export type TrustGroupKey = 'voice_and_brand' | 'safety_and_privacy' | 'quality_and_accuracy';

export interface TrustGroup {
  key: TrustGroupKey;
  label: string;
}

/** Display order for the three "your rules" group cards (TC-D2). */
export const TRUST_GROUPS: TrustGroup[] = [
  { key: 'voice_and_brand', label: 'Voice & brand' },
  { key: 'safety_and_privacy', label: 'Safety & privacy' },
  { key: 'quality_and_accuracy', label: 'Quality & accuracy' },
];

/** Instant, always-on detectors — the "Safety & privacy" group. */
const SAFETY_DETECTORS = new Set(['pii', 'injection', 'schema', 'size_format']);

/** Judge-reviewed detectors that only run after the reply — "Quality & accuracy". */
const QUALITY_DETECTORS = new Set([
  'injection_llm',
  'moderation',
  'groundedness',
  'policy_compliance',
]);

/**
 * Which group a `GuardrailRule` row sorts into. Policies (the ⚖ rows under
 * "Voice & brand") aren't detectors and don't go through this — they group by
 * being policies at all.
 */
export function groupForDetector(detector: string): TrustGroupKey {
  if (QUALITY_DETECTORS.has(detector)) return 'quality_and_accuracy';
  if (SAFETY_DETECTORS.has(detector)) return 'safety_and_privacy';
  return 'safety_and_privacy';
}

// -- enforcement copy (TC-D3) ------------------------------------------------

/**
 * "Always enforced" / "Guidance" — the only two words TC-D3 allows on the
 * Trust page for enforcement. The wire vocabulary (`advisory`/`mandatory`)
 * is unchanged; this is copy only.
 */
export function enforcementLabel(enforcement: PolicyEnforcement): string {
  return enforcement === 'mandatory' ? 'Always enforced' : 'Guidance';
}

// -- policy preview client (T2: POST /api/policies/preview) -----------------

export interface PolicyPreviewIn {
  name: string;
  content_md: string;
  enforcement: PolicyEnforcement;
  sample_reply: string;
}

export interface PolicyPreviewOut {
  violated: boolean;
  action: string;
  reason: string | null;
  confidence: number;
}

/** Dry-runs the real `policy_compliance` detector against a pasted reply
 * (TC-D6). Records no `guardrail_event` — this is a preview, never a
 * decision. 409s as `judge_not_configured` when no judge profile resolves. */
export const previewPolicy = (body: PolicyPreviewIn) =>
  api<PolicyPreviewOut>('/api/policies/preview', { method: 'POST', body });
