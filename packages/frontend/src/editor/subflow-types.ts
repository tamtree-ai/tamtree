/**
 * subflow-types — the display-graph node type for an expanded sub-workflow.
 *
 * Its own module so `SubflowGroupNode` and `FlowCanvas` can both name it
 * without either importing the other: the component needs the type to render,
 * the canvas needs it to build the node it renders from.
 */

import type { Node } from '@xyflow/react';

import type { TamtreeNodeData } from './convert';

/** What the frame's header needs, on top of everything the collapsed tile
 *  already carries. Callbacks rather than ids, because the state that owns
 *  expansion lives in `FlowCanvas` and never in the graph. */
export interface SubflowGroupData extends TamtreeNodeData {
  subflow: {
    readonly childFlowId: string;
    readonly childName: string;
    readonly steps: number;
    /** The child has a draft ahead of its published version, so this preview
     *  and what a run would actually execute are not the same thing. */
    readonly unpublishedChanges: boolean;
    readonly onCollapse: () => void;
  };
}

/** The node type React Flow renders through `SubflowGroupNode`. It carries the
 *  *step's* id — an expanded step is the same node as a collapsed one, which
 *  is what lets its edges survive the change of shape. */
export type SubflowGroupNodeType = Node<SubflowGroupData, 'subflowGroup'>;
