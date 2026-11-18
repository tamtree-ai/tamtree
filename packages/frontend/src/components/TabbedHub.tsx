/**
 * One rail line, several views: a tab strip over pages that keep their own hero
 * and content untouched (nav-focus). The tab lives in `?tab=` so a view is a
 * link you can share and the back button walks between views; the first tab is
 * the default and leaves the URL bare, so `/models` stays `/models`.
 *
 * Deliberately not a rewrite of the pages inside: each is still the page it
 * was, rendered under the strip. Merging their heroes is a later polish, not a
 * reason to put six listings at risk.
 */

import type { ReactNode } from 'react';
import { useSearchParams } from 'react-router';

import { Tabs, TabsList, TabsTrigger } from './ui';

export interface HubTab {
  value: string;
  label: string;
  render: () => ReactNode;
}

export function TabbedHub({ label, tabs }: { label: string; tabs: HubTab[] }) {
  const [params, setParams] = useSearchParams();
  const requested = params.get('tab');
  const active = tabs.find((tab) => tab.value === requested) ?? tabs[0]!;

  function select(value: string) {
    setParams(
      (prev) => {
        const next = new URLSearchParams(prev);
        if (value === tabs[0]!.value) next.delete('tab');
        else next.set('tab', value);
        return next;
      },
      { replace: false },
    );
  }

  return (
    <>
      <Tabs value={active.value} onValueChange={select} className="mb-4">
        <TabsList aria-label={label} variant="underline">
          {tabs.map((tab) => (
            <TabsTrigger key={tab.value} value={tab.value}>
              {tab.label}
            </TabsTrigger>
          ))}
        </TabsList>
      </Tabs>
      {active.render()}
    </>
  );
}
