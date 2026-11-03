import { describe, expect, it } from 'vitest';

import { categoryOf, failureCopy, parseRunFailure, parseStepFailure } from './run-errors';

const bag = (over: Record<string, unknown> = {}) => ({
  code: 'workflow.invalid_definition',
  category: 'workflow',
  message: 'The "greet" step has no template.',
  ref: 'ERR-abc',
  retryable: 'False',
  attempt: '1',
  node_id: 'greet',
  ...over,
});

describe('categoryOf', () => {
  it('reads blame off the code, not off a field that could disagree', () => {
    expect(categoryOf('workflow.invalid_definition')).toBe('workflow');
    expect(categoryOf('resource.flow_unpublished')).toBe('resource');
    expect(categoryOf('platform.schema_drift')).toBe('platform');
    expect(categoryOf('transient.database')).toBe('transient');
  });

  it('calls anything it does not recognise ours', () => {
    // The taxonomy is append-only in the SDK; a worker newer than this build
    // still classifies correctly by prefix, and a code with no prefix at all
    // (`composer_failed`) is the platform's until proven otherwise. Guessing
    // "the tenant's" here would blame a customer for our bug.
    expect(categoryOf('platform.something_new')).toBe('platform');
    expect(categoryOf('composer_failed')).toBe('platform');
    expect(categoryOf('')).toBe('platform');
  });
});

describe('parseRunFailure', () => {
  it('reads the classified record off the run row', () => {
    expect(parseRunFailure(bag())).toEqual({
      code: 'workflow.invalid_definition',
      category: 'workflow',
      message: 'The "greet" step has no template.',
      ref: 'ERR-abc',
      nodeId: 'greet',
      attempt: 1,
      modelProfile: null,
    });
  });

  it('reads the model profile a provider refused', () => {
    const failure = parseRunFailure(
      bag({ code: 'resource.model_access_denied', model_profile: 'Bedrock_Haiku' }),
    );
    expect(failure?.modelProfile).toBe('Bedrock_Haiku');
  });

  it('is null for anything that is not a classified fault', () => {
    // A cancel writes its reason to the same column, and a run cancelled on
    // budget must not be rendered as a failure with a blame assignment.
    expect(parseRunFailure({ message: 'budget_exceeded', node_id: '' })).toBeNull();
    expect(parseRunFailure(null)).toBeNull();
    expect(parseRunFailure(undefined)).toBeNull();
  });

  it('survives the jsonb bag being all strings', () => {
    const failure = parseRunFailure(bag({ attempt: '3', node_id: '' }));
    expect(failure?.attempt).toBe(3);
    expect(failure?.nodeId).toBeNull(); // "" is the store's absent node, not a node
  });
});

describe('failureCopy', () => {
  const copyFor = (code: string, over: Record<string, unknown> = {}) =>
    failureCopy(parseRunFailure(bag({ code, ...over }))!);

  it('tells the tenant a workflow problem is theirs to fix, in their words', () => {
    const copy = copyFor('workflow.invalid_definition');
    expect(copy.tone).toBe('warn');
    expect(copy.showMessage).toBe(true); // the worker's sentence is domain language
    expect(copy.title).toMatch(/problem in the workflow/i);
  });

  it('tells the tenant a platform problem is not theirs, and shows no detail', () => {
    const copy = copyFor('platform.schema_drift');
    expect(copy.tone).toBe('danger');
    expect(copy.showMessage).toBe(false);
    expect(copy.lead).toMatch(/not the cause/i);
  });

  it('says a transient failure is worth re-running, and counts the tries', () => {
    expect(copyFor('transient.database').lead).toMatch(/re-running may succeed/i);
    expect(copyFor('transient.database', { attempt: '3' }).lead).toMatch(/tried 3 times/i);
  });

  it('overrides only where the category copy would leave no next move', () => {
    expect(copyFor('resource.flow_unpublished').lead).toMatch(/publish the workflow it calls/i);
    expect(copyFor('resource.missing').title).toMatch(/something it needs is missing/i);
  });

  it('tells a resource failure that its references were checked at publish', () => {
    // T4.3: publish now refuses a flow whose references do not resolve, so one
    // reaching a *run* means something moved afterwards. Without saying so, the
    // copy reads as "you shipped this broken" — which is now never true.
    const lead = copyFor('resource.missing').lead;
    expect(lead).toMatch(/since been deleted or unpublished/i);
    expect(lead).toMatch(/re-publish/i);
  });

  it('sends a blocked address to the person who can allow it', () => {
    // The worker's sentence names the host but speaks allowlist; the author's
    // next move may be to ask for it rather than to edit anything.
    const copy = copyFor('workflow.egress_blocked');
    expect(copy.tone).toBe('warn'); // theirs to resolve, not our outage
    expect(copy.showMessage).toBe(true); // the sentence names the host
    expect(copy.lead).toMatch(/ask an administrator/i);
  });

  it('sends a provider refusal to the provider account, with its reason shown', () => {
    // The `resource` lead says "re-publish", which cannot fix a denied model.
    const copy = copyFor('resource.model_access_denied');
    expect(copy.title).toMatch(/model provider refused access/i);
    expect(copy.lead).toMatch(/provider account/i);
    expect(copy.lead).not.toMatch(/re-publish/i);
    expect(copy.showMessage).toBe(true); // the provider's own sentence
    expect(copy.tone).toBe('warn');
    expect(copy.chip).toBe('Model access');
    expect(copyFor('resource.model_not_found').chip).toBe('Model missing');
  });

  it('names an unavailable model provider but keeps the transient lead', () => {
    const copy = copyFor('transient.llm_provider', { attempt: '3' });
    expect(copy.title).toMatch(/model provider was unavailable/i);
    expect(copy.lead).toMatch(/tried 3 times/i);
    expect(copy.showMessage).toBe(false);
  });

  it('degrades an unknown code to its category rather than rendering nothing', () => {
    // This is what keeps the taxonomy append-only: a code shipped by a newer
    // worker reads correctly here with no frontend release behind it.
    const copy = copyFor('workflow.some_future_reason');
    expect(copy.title).toBe(copyFor('workflow.invalid_definition').title);
    expect(copy.chip).toBe('Workflow');
  });
});

describe('parseStepFailure — the line', () => {
  it('reads a Code step’s line back out of the stringified bag', () => {
    expect(parseStepFailure({ message: 'KeyError', line: '12' }).line).toBe(12);
  });

  it('is null for every step that has none, and for anything that is not a line', () => {
    expect(parseStepFailure({ message: 'boom' }).line).toBeNull();
    for (const line of ['0', '-3', '1.5', 'twelve', '']) {
      expect(parseStepFailure({ message: 'boom', line }).line).toBeNull();
    }
  });
});
