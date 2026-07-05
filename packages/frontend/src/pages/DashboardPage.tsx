import { Link } from 'react-router';

import { Card, CardContent, CardHeader, CardTitle } from '../components/ui/card';

export function DashboardPage() {
  return (
    <div className="p-8">
      <h1 className="text-xl font-semibold text-ink">Home</h1>
      <p className="mt-1 text-sm text-ink-3">
        Spend, quality, and activity insights arrive with the dashboard rollups (P9).
      </p>
      <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Build a workflow</CardTitle>
          </CardHeader>
          <CardContent className="pt-2 text-sm text-ink-2">
            Open the canvas and connect nodes into a pipeline.{' '}
            <Link to="/flows" className="font-medium text-brand-ink hover:underline">
              Go to workflows
            </Link>
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Watch your runs</CardTitle>
          </CardHeader>
          <CardContent className="pt-2 text-sm text-ink-2">
            Every execution with per-step detail.{' '}
            <Link to="/runs" className="font-medium text-brand-ink hover:underline">
              Go to runs
            </Link>
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Connect your models</CardTitle>
          </CardHeader>
          <CardContent className="pt-2 text-sm text-ink-2">
            Add an API key or a local endpoint.{' '}
            <Link to="/models" className="font-medium text-brand-ink hover:underline">
              Go to models
            </Link>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
