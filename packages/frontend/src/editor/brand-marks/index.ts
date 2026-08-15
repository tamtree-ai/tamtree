/**
 * Official multicolour brand marks, vendored via `npx @thesvg/cli add` (see
 * the subproject spec, W2.6 §5, D2) — MIT tooling, marks remain their owners'
 * trademarks under nominative fair use. No runtime dependency: these are
 * plain `.tsx` files committed to the repo, not an npm package.
 *
 * Every generated file needed the same hand-fix after vendoring: the CLI's
 * `--format jsx` output never spreads `{...props}` onto the `<svg>` (so
 * callers couldn't set `width`/`height`), and three files carried raw HTML
 * artifacts JSX rejects outright — a string `style="..."` (React requires an
 * object), `xml:space` (React wants the camelCase `xmlSpace`), and a
 * deprecated `enable-background` attribute with no modern effect. Telegram's
 * gradient also had a bare `id="a"`, generic enough to collide with any other
 * SVG's `<linearGradient id="a">` sharing the document — renamed
 * `telegram-a`. Re-check all of this after re-vendoring, not just this list.
 *
 * AWS is the one exception to "recolour freely": theSVG's AWS Architecture
 * icons are CC BY-ND 2.0 (No Derivatives), so `AwsIcon` must render exactly
 * as vendored — no `fill` override via `currentColor` tricks, no recolouring
 * for dark mode. Every other mark here is MIT-tooling and safe to treat like
 * any other icon.
 */

import { AwsIcon } from './aws';
import { GithubIcon } from './github';
import { GmailIcon } from './gmail';
import { GoogleSheetsIcon } from './google-sheets';
import { NotionIcon } from './notion';
import { PostgresqlIcon } from './postgresql';
import { SlackIcon } from './slack';
import { TelegramIcon } from './telegram';

export const BRAND_ICON = {
  slack: SlackIcon,
  gmail: GmailIcon,
  github: GithubIcon,
  telegram: TelegramIcon,
  notion: NotionIcon,
  'google-sheets': GoogleSheetsIcon,
  postgresql: PostgresqlIcon,
  aws: AwsIcon,
} as const;

export type BrandSlug = keyof typeof BRAND_ICON;
