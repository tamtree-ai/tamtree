export interface ToolSpec {
  id: string;
  kind: 'native' | 'mcp_external' | 'community' | 'code' | 'workflow';
  side_effecting: boolean;
  allow_autonomous?: boolean;
  endpoint?: string | null;
  entrypoint?: string | null;
}
