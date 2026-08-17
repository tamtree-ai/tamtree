/**
 * An asset's own bytes, rendered inline — real media for image/audio/video, a
 * glyph tile for everything else.
 *
 * Lifted out of `AssetsPage` when the side panel became `/assets/:id`: the card
 * grid and the detail page both show the same asset, and a second copy of this
 * would have been the first thing to drift.
 *
 * Content rides the attachment endpoint (SEC-E5). `<img>`/`<audio>`/`<video>`
 * ignore `Content-Disposition`, so they render inline where a navigation to the
 * same URL would download.
 */

import { assetContentUrl, type Asset } from '../../lib/assets';

const KIND_GLYPH: Record<string, string> = {
  image: '🖼️',
  video: '🎬',
  audio: '🎵',
  font: '🔤',
  logo: '✳️',
  banner: '🏷️',
  other: '📄',
};

export function AssetPreview({ asset, compact = false }: { asset: Asset; compact?: boolean }) {
  const src = assetContentUrl(asset.id);
  if (asset.mime_type.startsWith('image/')) {
    return (
      <img src={src} alt={asset.name} loading="lazy" className="h-full w-full object-cover" />
    );
  }
  if (asset.mime_type.startsWith('audio/')) {
    return <audio controls src={src} className="w-full" />;
  }
  if (asset.mime_type.startsWith('video/') && !compact) {
    return <video controls src={src} className="max-h-full max-w-full" />;
  }
  return (
    <span className="text-2xl" aria-hidden>
      {KIND_GLYPH[asset.kind] ?? KIND_GLYPH.other}
    </span>
  );
}
