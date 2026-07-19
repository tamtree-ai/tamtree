import { ReactFlowProvider } from '@xyflow/react';
import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { MEMBER_NODE_TYPE, type MemberCanvasNode } from './convert';
import { MemberNode } from './MemberNode';
import type { SyntheticMemberNode } from './members-projection';

function renderMember(member: Partial<SyntheticMemberNode>, selected = false) {
  const full: SyntheticMemberNode = {
    id: 'member:agent_1:0',
    agentNodeId: 'agent_1',
    index: 0,
    position: { x: 0, y: 0 },
    name: '',
    description: '',
    toolCount: 0,
    skillCount: 0,
    member: {},
    ...member,
  };
  const node: MemberCanvasNode = {
    id: full.id,
    type: MEMBER_NODE_TYPE,
    position: full.position,
    data: { member: full },
  };
  return render(
    <ReactFlowProvider>
      <MemberNode
        id={node.id}
        type={MEMBER_NODE_TYPE}
        data={node.data}
        selected={selected}
        dragging={false}
        zIndex={0}
        isConnectable
        positionAbsoluteX={0}
        positionAbsoluteY={0}
        deletable={false}
        selectable={false}
        draggable={false}
      />
    </ReactFlowProvider>,
  );
}

describe('MemberNode', () => {
  it('shows the member name and description', () => {
    renderMember({ name: 'Researcher', description: 'finds sources' });
    expect(screen.getByText('Researcher')).toBeInTheDocument();
    expect(screen.getByText('finds sources')).toBeInTheDocument();
  });

  it('falls back to a placeholder for an unnamed member', () => {
    renderMember({ name: '' });
    expect(screen.getByText('Unnamed member')).toBeInTheDocument();
  });

  it('shows singular/plural tool and skill chips, hiding zero counts', () => {
    renderMember({ name: 'X', toolCount: 1, skillCount: 3 });
    expect(screen.getByText('1 tool')).toBeInTheDocument();
    expect(screen.getByText('3 skills')).toBeInTheDocument();
  });

  it('renders no chips when a member has no tools or skills', () => {
    renderMember({ name: 'Bare' });
    expect(screen.queryByText(/tool|skill/)).not.toBeInTheDocument();
  });
});
