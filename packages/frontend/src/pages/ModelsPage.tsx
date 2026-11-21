/**
 * /models — the §5 model profiles page (P4.1): every AI model the workspace
 * can use, in plain language. Pick the workspace default, remove ones you no
 * longer need, and open one to change or test it.
 *
 * Add and edit both leave this page. There used to be one bordered box above
 * the table serving as both: pressing Edit on a row loaded it into the *create*
 * form, so the form's meaning depended on state the row could not show, the
 * primary flipped between "Add model" and "Cancel", and nothing here had a URL.
 * They are `/models/new` and `/models/:id` now, and Test connection went with
 * them — a probe result belongs beside the profile it measured, not in a cell
 * that clears on the next render.
 *
 * Keys are still write-only: this page only ever shows "Key saved".
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Plus, SquarePen, Trash2 } from 'lucide-react';
import { useState } from 'react';
import { Link, useNavigate } from 'react-router';

import {
  Badge,
  Button,
  ConfirmDialog,
  EmptyState,
  LIST_PAGE_FRAME,
  PageHeader,
  RowActionButton,
  RowActions,
  Switch,
  Table,
  TableFrame,
  TableSkeleton,
  Td,
  TdTitle,
  Th,
  Tr,
  useToast,
} from '../components/ui';
import { providerLabel } from '../lib/model-providers';
import {
  deleteModelProfile,
  listModelProfiles,
  modalityLabel,
  updateModelProfile,
  type ModelProfile,
} from '../lib/models';

export function ModelsPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { toast } = useToast();
  const profiles = useQuery({ queryKey: ['model-profiles'], queryFn: listModelProfiles });
  const [deleting, setDeleting] = useState<ModelProfile | null>(null);

  const invalidate = () => {
    void queryClient.invalidateQueries({ queryKey: ['model-profiles'] });
    void queryClient.invalidateQueries({ queryKey: ['models'] });
  };

  const setDefault = useMutation({
    mutationFn: ({ id, isDefault }: { id: string; isDefault: boolean }) =>
      updateModelProfile(id, { is_default: isDefault }),
    onSuccess: invalidate,
    onError: () => toast('Could not change the workspace default.', 'error'),
  });

  const remove = useMutation({
    mutationFn: (id: string) => deleteModelProfile(id),
    onSuccess: () => {
      invalidate();
      setDeleting(null);
      toast('Model removed.', 'success');
    },
    onError: () => toast('Could not remove this model.', 'error'),
  });

  return (
    <div className={LIST_PAGE_FRAME}>
      <PageHeader
        sticky
        title="Models"
        lede="The AI models your workflows and agents can use."
        docs="user-guide/models/add-a-model"
        actions={
          <Button
            icon={<Plus className="h-4 w-4" aria-hidden />}
            onClick={() => navigate('/models/new')}
          >
            Add model
          </Button>
        }
      />

      {profiles.isLoading && <TableSkeleton className="mt-6" columns={5} />}
      {profiles.isError && (
        <p className="mt-6 text-sm text-danger-ink">
          Couldn’t load your models — refresh to try again.
        </p>
      )}

      {profiles.data && profiles.data.items.length === 0 && (
        <EmptyState
          className="mt-6"
          title="No models yet."
          detail="Add a model so your workflows and agents have something to think with."
          action={
            <Button className="mt-4" variant="secondary" onClick={() => navigate('/models/new')}>
              Add your first model
            </Button>
          }
        />
      )}

      {profiles.data && profiles.data.items.length > 0 && (
        <TableFrame className="mt-6">
          <Table>
            <thead>
              <Tr>
                <Th>Name</Th>
                <Th>Model</Th>
                <Th fit>For</Th>
                <Th fit>Key</Th>
                <Th fit>Default</Th>
                <Th fit aria-label="Actions" />
              </Tr>
            </thead>
            <tbody>
              {profiles.data.items.map((profile: ModelProfile) => (
                <Tr key={profile.id}>
                  <TdTitle>
                    <Link to={`/models/${profile.id}`} className="hover:underline">
                      {profile.name}
                    </Link>
                  </TdTitle>
                  <Td className="text-ink-2">
                    {providerLabel(profile.provider)} · {profile.model}
                  </Td>
                  <Td fit>
                    <Badge tone="neutral">{modalityLabel(profile.modality)}</Badge>
                  </Td>
                  <Td fit>
                    {profile.has_credential ? (
                      <Badge tone="good">Key saved</Badge>
                    ) : (
                      <Badge tone="neutral">No key</Badge>
                    )}
                  </Td>
                  <Td fit>
                    <Switch
                      checked={profile.is_default}
                      aria-label={`Use ${profile.name} by default`}
                      onCheckedChange={(checked) =>
                        setDefault.mutate({ id: profile.id, isDefault: checked })
                      }
                    />
                  </Td>
                  <RowActions>
                    <RowActionButton
                      label={`Edit ${profile.name}`}
                      icon={<SquarePen size={15} aria-hidden />}
                      onClick={() => navigate(`/models/${profile.id}`)}
                    />
                    <RowActionButton
                      danger
                      label={`Remove ${profile.name}`}
                      icon={<Trash2 size={15} aria-hidden />}
                      onClick={() => setDeleting(profile)}
                    />
                  </RowActions>
                </Tr>
              ))}
            </tbody>
          </Table>
        </TableFrame>
      )}

      <ConfirmDialog
        isOpen={deleting !== null}
        onClose={() => setDeleting(null)}
        onConfirm={() => deleting && remove.mutate(deleting.id)}
        title={deleting ? `Remove “${deleting.name}”?` : 'Remove this model?'}
        description="Anything still pointing at this profile falls back to the workspace default. The stored key is deleted with it."
        confirmLabel="Remove model"
        danger
        isConfirming={remove.isPending}
      />
    </div>
  );
}
