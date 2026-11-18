/**
 * The three merged rail lines (nav-focus): Models + Collections, Feedback +
 * Suggested fixes, Connections (Tools & MCP + Credentials). Each is a
 * `TabbedHub` over the existing pages; the old URLs redirect here (App.tsx).
 */

import { TabbedHub } from '../components/TabbedHub';
import { CredentialsPage } from './CredentialsPage';
import { FeedbackPage } from './FeedbackPage';
import { ModelCollectionsPage } from './ModelCollectionsPage';
import { ModelsPage } from './ModelsPage';
import { ProposalsPage } from './ProposalsPage';
import { ToolsPage } from './ToolsPage';

export function ModelsHubPage() {
  return (
    <TabbedHub
      label="Models view"
      tabs={[
        { value: 'models', label: 'Models', render: () => <ModelsPage /> },
        { value: 'collections', label: 'Collections', render: () => <ModelCollectionsPage /> },
      ]}
    />
  );
}

export function FeedbackHubPage() {
  return (
    <TabbedHub
      label="Feedback view"
      tabs={[
        { value: 'feedback', label: 'Feedback', render: () => <FeedbackPage /> },
        { value: 'fixes', label: 'Suggested fixes', render: () => <ProposalsPage /> },
      ]}
    />
  );
}

export function ConnectionsHubPage() {
  return (
    <TabbedHub
      label="Connections view"
      tabs={[
        { value: 'tools', label: 'Tools & MCP', render: () => <ToolsPage /> },
        { value: 'credentials', label: 'Credentials', render: () => <CredentialsPage /> },
      ]}
    />
  );
}
