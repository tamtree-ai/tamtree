/**
 * The editor's own screens that are composed through the extension registry
 * (`ext/registry`), so the registry is used in every build and not only in one
 * that carries an extension.
 *
 * Observability is a page of its own under `/settings` rather than a Settings
 * tab, because a viewer may read it while the rest of Settings is admin-only
 * (OB-T8). That is exactly what a registered settings section is.
 */

import { Activity, Database } from 'lucide-react';

import { registerEditorExtension } from '../ext/registry';
import { ObservabilityPage } from './ObservabilityPage';
import { VectorStoresPage } from './VectorStoresPage';

registerEditorExtension({
  name: 'editor-observability',
  settingsSections: [
    {
      path: 'observability',
      label: 'Observability',
      description: 'What runs record, and the tracing backend it is sent to.',
      icon: Activity,
      element: <ObservabilityPage />,
    },
    {
      // Knowledge indexing 3.4: editors connect stores while setting up a
      // knowledge base, and the rest of Settings is admin-only.
      path: 'vector-stores',
      label: 'Vector stores',
      description: 'The stores your knowledge bases keep their vectors in.',
      icon: Database,
      element: <VectorStoresPage />,
    },
  ],
});
