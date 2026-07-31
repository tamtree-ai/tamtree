/**
 * Task 7.3 — derived, not stored, agent identity colour (revises D-AI23: a
 * neutral initial is replaced by a stable per-agent hue, so colour + letters
 * become the thing users recognise). Pure, no React, no dependency: a
 * generated SVG avatar would be more code, wouldn't inherit the theme, and
 * wouldn't survive a dark-mode switch without extra work (phase-7 handover).
 *
 * `agentHue` must be stable across reloads and machines for a given id —
 * FNV-1a is a well-specified 32-bit hash over basic arithmetic, so every JS
 * engine produces the same bucket for the same string.
 */

const IDENTITY_BUCKETS = 12;

export function agentHue(id: string): number {
  let hash = 0x811c9dc5;
  for (let i = 0; i < id.length; i++) {
    hash ^= id.charCodeAt(i);
    hash = Math.imul(hash, 0x01000193);
  }
  return (hash >>> 0) % IDENTITY_BUCKETS;
}

// Literal class names, one per bucket — Tailwind's build-time scanner only
// picks up class names it can see as text, so these can't be assembled from
// a template string (`bg-identity-${n}-soft`) at runtime.
const IDENTITY_CLASSES: readonly { bg: string; text: string; border: string }[] = [
  { bg: 'bg-identity-0-soft', text: 'text-identity-0-ink', border: 'border-identity-0-ink/35' },
  { bg: 'bg-identity-1-soft', text: 'text-identity-1-ink', border: 'border-identity-1-ink/35' },
  { bg: 'bg-identity-2-soft', text: 'text-identity-2-ink', border: 'border-identity-2-ink/35' },
  { bg: 'bg-identity-3-soft', text: 'text-identity-3-ink', border: 'border-identity-3-ink/35' },
  { bg: 'bg-identity-4-soft', text: 'text-identity-4-ink', border: 'border-identity-4-ink/35' },
  { bg: 'bg-identity-5-soft', text: 'text-identity-5-ink', border: 'border-identity-5-ink/35' },
  { bg: 'bg-identity-6-soft', text: 'text-identity-6-ink', border: 'border-identity-6-ink/35' },
  { bg: 'bg-identity-7-soft', text: 'text-identity-7-ink', border: 'border-identity-7-ink/35' },
  { bg: 'bg-identity-8-soft', text: 'text-identity-8-ink', border: 'border-identity-8-ink/35' },
  { bg: 'bg-identity-9-soft', text: 'text-identity-9-ink', border: 'border-identity-9-ink/35' },
  { bg: 'bg-identity-10-soft', text: 'text-identity-10-ink', border: 'border-identity-10-ink/35' },
  { bg: 'bg-identity-11-soft', text: 'text-identity-11-ink', border: 'border-identity-11-ink/35' },
];

export function agentIdentityClasses(id: string): { bg: string; text: string; border: string } {
  return IDENTITY_CLASSES[agentHue(id)];
}
