import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { AttachmentChips, attachmentChips } from './AttachmentChips';

const held = { id: 'b1', mime_type: 'image/png', size_bytes: 2048, storage_key: 'ws/w/binary/b1' };
const inS3 = {
  id: 'b2',
  mime_type: 'video/mp4',
  size_bytes: 4_200_000,
  storage_key: 'ws/w/runs/r/binary/b2',
  source: { kind: 's3', bucket: 'renders', key: 'jobs/1/out.mp4', credential_id: 'c' },
  source_sig: 'sig',
};
const byLink = {
  id: 'b3',
  mime_type: 'text/vtt',
  size_bytes: 0,
  storage_key: 'ws/w/runs/r/binary/b3',
  source: { kind: 'url', url: 'https://cdn.example.com/out.vtt?X-Amz-Signature=secret' },
  source_sig: 'sig',
};

describe('attachmentChips', () => {
  it('says where each file is, and that an external one is not copied yet', () => {
    const chips = attachmentChips([{ json: {}, binary: { cover: held, mp4: inS3, srt: byLink } }]);
    expect(chips.map((chip) => [chip.name, chip.where])).toEqual([
      ['cover', 'in Tamtree'],
      ['mp4', 'in s3://renders/jobs/1/out.mp4 · copied when a step reads it'],
      ['srt', 'at cdn.example.com · copied when a step reads it'],
    ]);
  });

  it('never puts a signed link on screen', () => {
    render(<AttachmentChips items={[{ json: {}, binary: { srt: byLink } }]} />);
    expect(screen.getByRole('list', { name: 'Attachments' }).textContent).not.toContain('secret');
  });

  it('renders nothing for items without files', () => {
    const { container } = render(<AttachmentChips items={[{ json: { a: 1 } }]} />);
    expect(container.firstChild).toBeNull();
  });
});
