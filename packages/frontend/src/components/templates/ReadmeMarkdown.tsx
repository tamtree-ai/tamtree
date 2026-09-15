/**
 * A7b — a template package's README, rendered (`03` §4 A7b).
 *
 * The safety argument lives in `lib/readme-markdown.ts`, and it is worth
 * restating where the JSX is: this component maps a closed AST onto React
 * elements and **never builds a markup string**. There is no `innerHTML` call
 * to audit, no sanitiser allowlist to keep correct, and no way for input to
 * reach the DOM as anything but text or one of the elements written literally
 * below. A `<script>` in a README is characters in a `<p>`, because nothing
 * here can produce an element the AST has no node for.
 *
 * Links are the one place untrusted input reaches an attribute. `safeHref`
 * has already refused anything that is not http/https/mailto by the time a
 * `link` node exists, and every anchor carries `rel="nofollow noopener"` with
 * `target="_blank"` — the catalog links outward, to authors we do not vouch
 * for.
 */

import { Fragment } from 'react';

import { parseReadme, type BlockNode, type InlineNode } from '../../lib/readme-markdown';

/** Headings step down two sizes and stop: a README is a panel, not a page. */
const HEADING_CLASS: Record<number, string> = {
  1: 'mt-5 mb-2 text-base font-semibold text-ink first:mt-0',
  2: 'mt-5 mb-2 text-sm font-semibold text-ink first:mt-0',
  3: 'mt-4 mb-1.5 text-sm font-semibold text-ink-2 first:mt-0',
  4: 'mt-4 mb-1.5 text-sm font-semibold text-ink-2 first:mt-0',
  5: 'mt-4 mb-1.5 text-sm font-semibold text-ink-2 first:mt-0',
  6: 'mt-4 mb-1.5 text-sm font-semibold text-ink-2 first:mt-0',
};

function Inline({ nodes }: { nodes: InlineNode[] }) {
  return (
    <>
      {nodes.map((node, index) => {
        switch (node.kind) {
          case 'text':
            return <Fragment key={index}>{node.value}</Fragment>;
          case 'code':
            return (
              <code
                key={index}
                className="rounded bg-surface-2 px-1 py-0.5 font-mono text-xs text-ink"
              >
                {node.value}
              </code>
            );
          case 'strong':
            return (
              <strong key={index} className="font-semibold text-ink">
                <Inline nodes={node.children} />
              </strong>
            );
          case 'emphasis':
            return (
              <em key={index} className="italic">
                <Inline nodes={node.children} />
              </em>
            );
          case 'link':
            return (
              <a
                key={index}
                href={node.href}
                target="_blank"
                rel="nofollow noopener"
                className="text-ink underline underline-offset-2 hover:text-ink-2"
              >
                <Inline nodes={node.children} />
              </a>
            );
        }
      })}
    </>
  );
}

function Block({ node }: { node: BlockNode }) {
  switch (node.kind) {
    case 'heading': {
      // The AST's level is the author's; the element is chosen from a fixed
      // map so no input can name an arbitrary tag.
      const children = <Inline nodes={node.children} />;
      const className = HEADING_CLASS[node.level];
      if (node.level === 1) return <h1 className={className}>{children}</h1>;
      if (node.level === 2) return <h2 className={className}>{children}</h2>;
      if (node.level === 3) return <h3 className={className}>{children}</h3>;
      if (node.level === 4) return <h4 className={className}>{children}</h4>;
      if (node.level === 5) return <h5 className={className}>{children}</h5>;
      return <h6 className={className}>{children}</h6>;
    }
    case 'paragraph':
      return (
        <p className="my-2 leading-relaxed text-ink-2 first:mt-0">
          <Inline nodes={node.children} />
        </p>
      );
    case 'list': {
      const items = node.items.map((item, index) => (
        <li key={index} className="my-1">
          <Inline nodes={item} />
        </li>
      ));
      return node.ordered ? (
        <ol className="my-2 list-decimal pl-5 text-ink-2 first:mt-0">{items}</ol>
      ) : (
        <ul className="my-2 list-disc pl-5 text-ink-2 first:mt-0">{items}</ul>
      );
    }
    case 'codeBlock':
      return (
        <pre className="my-3 overflow-x-auto rounded-md bg-surface-2 p-3 first:mt-0">
          <code className="font-mono text-xs text-ink-2">{node.value}</code>
        </pre>
      );
  }
}

/**
 * `source` is raw README text straight off the package. It is never trusted
 * and never needs to be — see the module note.
 */
export function ReadmeMarkdown({ source }: { source: string }) {
  const blocks = parseReadme(source);

  if (blocks.length === 0) {
    return <p className="text-sm text-ink-3">This package's readme is empty.</p>;
  }

  return (
    <div className="text-sm">
      {blocks.map((block, index) => (
        <Block key={index} node={block} />
      ))}
    </div>
  );
}
