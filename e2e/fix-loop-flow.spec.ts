import { test, expect } from '@playwright/test';

const PARENT_ID = '019fc4a1-23b7-7f74-a7df-50dc86de6df4';
const AGENT_ID = '019fc4a0-21d9-74e2-bf26-40fa5acea017';
const H = { 'X-Tamtree-Client': 'studio', 'Content-Type': 'application/json' };

test('fix loop flow', async ({ page }) => {
  await page.goto('http://localhost:5173/login');
  await page.fill('input[type="email"]', 'dev@tamtree.local');
  await page.fill('input[type="password"]', 'tamtree dev sandbox');
  await page.click('button[type="submit"]');
  await page.waitForTimeout(1000);

  const base = 'http://localhost:5173';

  // 1. Create the loop-body flow: Sub-workflow Trigger -> Agent step (Haiku Writer)
  const bodyDef = {
    api_version: 'tamtree.dev/v1',
    flow_type: 'pipeline',
    nodes: [
      {
        id: 'sub_trigger_1',
        type: 'tamtree.subworkflow_trigger',
        type_version: 1,
        params: {},
        position: [0, 0],
        settings: { retry_on_fail: false, max_retries: 3, on_error: 'stop', timeout_s: null },
        credentials: {},
      },
      {
        id: 'agent_step_1',
        type: 'tamtree.agent_step',
        type_version: 1,
        params: {
          agent_id: AGENT_ID,
          prompt: "{{ $json['word'] }}",
          dry_run: false,
          max_tool_calls: 8,
          model_tier: '',
        },
        position: [300, 0],
        settings: { retry_on_fail: false, max_retries: 3, on_error: 'stop', timeout_s: null },
        credentials: {},
      },
    ],
    connections: [
      { from_node: 'sub_trigger_1', from_port: 'main', to_node: 'agent_step_1', to_port: 'main' },
    ],
    nodes_in_order: ['sub_trigger_1', 'agent_step_1'],
    pinned_data: {},
    settings: { error_flow_id: null },
    variables: [],
  };

  const createRes = await page.request.post(`${base}/api/flows`, {
    headers: H,
    data: { name: 'Haiku Loop Body', flow_type: 'pipeline', definition: bodyDef },
  });
  console.log('CREATE_STATUS', createRes.status());
  const created = await createRes.json();
  console.log('CREATED', JSON.stringify(created));
  const bodyFlowId = created.id;

  const publishBodyRes = await page.request.post(`${base}/api/flows/${bodyFlowId}/publish`, { headers: H });
  console.log('PUBLISH_BODY_STATUS', publishBodyRes.status());
  console.log('PUBLISH_BODY', await publishBodyRes.text());

  // 2. Update the parent flow: Manual Trigger -> Split Out -> Loop -> Code (join verse)
  const parentDef = {
    api_version: 'tamtree.dev/v1',
    flow_type: 'pipeline',
    nodes: [
      {
        id: 'manual_trigger_1',
        type: 'tamtree.manual_trigger',
        type_version: 1,
        params: { input_schema: { words: ['blackholes', 'glacier', 'photon', 'tide'] } },
        position: [-863.8, -840.99],
        settings: { retry_on_fail: false, max_retries: 3, on_error: 'stop', timeout_s: null },
        credentials: {},
      },
      {
        id: 'split_out_1',
        type: 'tamtree.split_out',
        type_version: 1,
        params: { field: 'words', include: 'no_other_fields', destination_field: 'word' },
        position: [-700, -900],
        settings: { retry_on_fail: false, max_retries: 3, on_error: 'stop', timeout_s: null },
        credentials: {},
      },
      {
        id: 'loop_1',
        type: 'tamtree.loop',
        type_version: 1,
        params: {
          mode: 'for_each',
          flow_id: bodyFlowId,
          condition: '',
          batch_size: 1,
          on_item_error: 'stop',
          max_iterations: 25,
          on_max_iterations: 'fail',
        },
        position: [-566.07, -973.64],
        settings: { retry_on_fail: false, max_retries: 3, on_error: 'stop', timeout_s: null },
        credentials: {},
      },
      {
        id: 'code_1',
        type: 'tamtree.code',
        type_version: 1,
        params: {
          language: 'python',
          input_data: [],
          packages: [],
          code:
            "haikus = [item['json']['text'] for item in items]\n" +
            "verse = '\\n'.join(haikus)\n" +
            "items = [{'verse': verse, 'haikus': haikus}]\n",
          timeout_s: 30,
          network: 'off',
          network_hosts: [],
        },
        position: [-301.34, -1084.28],
        settings: { retry_on_fail: false, max_retries: 3, on_error: 'stop', timeout_s: null },
        credentials: {},
      },
    ],
    connections: [
      { from_node: 'manual_trigger_1', from_port: 'main', to_node: 'split_out_1', to_port: 'main' },
      { from_node: 'split_out_1', from_port: 'main', to_node: 'loop_1', to_port: 'main' },
      { from_node: 'loop_1', from_port: 'main', to_node: 'code_1', to_port: 'main' },
    ],
    nodes_in_order: ['manual_trigger_1', 'split_out_1', 'loop_1', 'code_1'],
    pinned_data: {
      manual_trigger_1: [{ json: { words: ['blackholes', 'glacier', 'photon', 'tide'] }, binary: null } as any],
    },
    settings: { error_flow_id: null },
    variables: [],
  };

  const updateRes = await page.request.put(`${base}/api/flows/${PARENT_ID}`, {
    headers: H,
    data: { definition: parentDef },
  });
  console.log('UPDATE_STATUS', updateRes.status());
  console.log('UPDATE_BODY', await updateRes.text());

  expect(createRes.status()).toBe(201);
  expect(publishBodyRes.status()).toBe(200);
  expect(updateRes.status()).toBe(200);

  // stash the new body flow id for the next script
  console.log('BODY_FLOW_ID=' + bodyFlowId);
});
