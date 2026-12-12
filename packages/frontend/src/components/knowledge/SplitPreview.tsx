/**
 * Knowledge indexing 4.4: see how documents would be cut, before deciding.
 *
 * A splitting setting only reaches the index when each document is read
 * again, and applying it to everything is a rebuild. This shows its effect on
 * one document first: an uploaded document of this base (its file is kept),
 * or a sample file chosen from disk. Nothing is embedded or stored, and the
 * settings are the ones on screen, unsaved changes included.
 */

import { useMutation } from '@tanstack/react-query';
import { useRef, useState } from 'react';

import { ApiError } from '../../lib/api';
import {
  documentLabel,
  type KbDocument,
  previewSplitting,
  type SplitPreviewRequest,
} from '../../lib/knowledge';
import {
  Button,
  noticeBox,
  noticeInk,
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '../ui';

const count = new Intl.NumberFormat('en');
const SAMPLE = '__sample__';

async function asBase64(file: File): Promise<string> {
  const bytes = new Uint8Array(await file.arrayBuffer());
  let binary = '';
  for (let i = 0; i < bytes.length; i += 0x8000) {
    binary += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  }
  return btoa(binary);
}

export function SplitPreview({
  kbId,
  documents,
  settings,
}: {
  kbId: string;
  documents: KbDocument[];
  /** The splitting settings on screen, saved or not. */
  settings: Pick<
    SplitPreviewRequest,
    'chunk_strategy' | 'chunk_target_tokens' | 'chunk_overlap_pct'
  >;
}) {
  const uploads = documents.filter((doc) => doc.source_kind === 'upload' && doc.parent_document_id === null);
  const [source, setSource] = useState<string>(uploads[0]?.id ?? SAMPLE);
  const [file, setFile] = useState<File | null>(null);
  const picker = useRef<HTMLInputElement>(null);

  const preview = useMutation({
    mutationFn: async () => {
      if (source !== SAMPLE) return previewSplitting(kbId, { ...settings, document_id: source });
      if (!file) throw new Error('Choose a sample file first.');
      return previewSplitting(kbId, {
        ...settings,
        content_base64: await asBase64(file),
        filename: file.name,
        mime_type: file.type || 'text/plain',
      });
    },
  });
  const result = preview.data;
  const ready = source !== SAMPLE || file !== null;

  return (
    <div className="flex flex-col gap-3 border-t border-line-2 pt-4" data-testid="split-preview">
      <div>
        <p className="text-sm font-medium text-ink">Preview the splitting</p>
        <p className="text-xs text-ink-3">
          How one document would be cut with the settings above. Nothing is indexed.
        </p>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <Select value={source} onValueChange={setSource}>
          <SelectTrigger aria-label="Document to preview" className="w-72">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {uploads.map((doc) => (
              <SelectItem key={doc.id} value={doc.id}>
                {documentLabel(doc)}
              </SelectItem>
            ))}
            <SelectItem value={SAMPLE}>A sample file…</SelectItem>
          </SelectContent>
        </Select>
        {source === SAMPLE && (
          <>
            <input
              ref={picker}
              type="file"
              className="sr-only"
              aria-label="Choose a sample file"
              onChange={(event) => setFile(event.target.files?.[0] ?? null)}
            />
            <Button variant="ghost" onClick={() => picker.current?.click()}>
              {file ? file.name : 'Choose file'}
            </Button>
          </>
        )}
        <Button
          variant="secondary"
          disabled={!ready || preview.isPending}
          onClick={() => preview.mutate()}
        >
          {preview.isPending ? 'Splitting…' : 'Preview'}
        </Button>
      </div>

      {preview.isError && (
        <p className={`rounded p-2 text-sm ${noticeBox('error')} ${noticeInk('error')}`} role="alert">
          {preview.error instanceof ApiError || preview.error instanceof Error
            ? preview.error.message
            : 'Couldn’t preview the splitting.'}
        </p>
      )}

      {result && (
        <div className="flex flex-col gap-2">
          <p className="text-sm text-ink-2">
            {count.format(result.total_pieces)} piece{result.total_pieces === 1 ? '' : 's'}, about{' '}
            {count.format(result.total_tokens)} tokens
            {result.total_pieces > result.pieces.length &&
              ` (showing the first ${result.pieces.length})`}
            .
          </p>
          {result.warnings.map((warning) => (
            <p key={warning} className="text-xs text-warn-ink">
              {warning}
            </p>
          ))}
          <ol className="flex max-h-96 flex-col gap-2 overflow-auto">
            {result.pieces.map((piece) => (
              <li key={piece.ord} className="rounded border border-line-2 bg-nested p-2">
                <p className="text-xs text-ink-3">
                  #{piece.ord + 1} · {count.format(piece.tokens)} tokens
                  {piece.headings_path.length > 0 && ` · ${piece.headings_path.join(' › ')}`}
                  {piece.page !== null && ` · page ${piece.page}`}
                </p>
                <p className="mt-1 line-clamp-4 whitespace-pre-wrap text-sm text-ink-2">
                  {piece.text}
                </p>
              </li>
            ))}
          </ol>
        </div>
      )}
    </div>
  );
}
