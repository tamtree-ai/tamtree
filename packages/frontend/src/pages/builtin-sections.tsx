/**
 * The editor's own screens that are composed through the extension registry
 * (`ext/registry`), so the registry is used in every build and not only in one
 * that carries an extension.
 *
 * Observability is a page of its own under `/settings` rather than a Settings
 * tab, because a viewer may read it while the rest of Settings is admin-only
 * (OB-T8). That is exactly what a registered settings section is.
 */

import { Activity } from 'lucide-react';

import { registerEditorExtension } from '../ext/registry';
import { ObservabilityPage } from './ObservabilityPage';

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
  ],
});
