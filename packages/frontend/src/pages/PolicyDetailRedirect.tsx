import { Navigate, useParams } from 'react-router';

/** `/policies/:id` → `/trust/policies/:id` (TC-D1), preserving the id. */
export function PolicyDetailRedirect() {
  const { id } = useParams<{ id: string }>();
  return <Navigate to={`/trust/policies/${id}`} replace />;
}
