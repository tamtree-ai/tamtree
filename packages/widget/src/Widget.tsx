import { useCallback, useEffect, useMemo, useRef, useState } from 'preact/hooks';

import { createSession, openConversation, sendMessage, streamUrl } from './api';
import {
  appendUserMessage,
  applyWidgetEvent,
  initialChatState,
  type WidgetChatMessage,
  type WidgetChatState,
} from './chat';
import { renderMarkdown } from './markdown';
import { followRun, type RunFollower } from './stream';
import type { WidgetConfig, WidgetMode } from './types';
import { loadVisitorId, saveVisitorId } from './visitor';

interface WidgetProps {
  config: WidgetConfig;
  apiBase: string;
}

/** The full P8.2 chat: a launcher + panel (or an inline region) that mints a
 * visitor session, opens the crew thread, and streams replies over SSE. The
 * transcript, composer, streaming, markdown, and the display modes all live
 * here; the mount/theming seam is set up in `bootstrap.tsx`. */
export function Widget({ config, apiBase }: WidgetProps) {
  const widgetId = config.widget_id;
  const mode: WidgetMode = config.config.mode ?? 'bubble';
  const inline = mode === 'inline';
  const title = config.config.title || config.name;
  const greeting = config.config.greeting || 'How can we help?';
  const placeholder = config.config.placeholder || 'Type a message…';

  const [open, setOpen] = useState(inline);
  const [chat, setChat] = useState<WidgetChatState>(initialChatState);
  const [sending, setSending] = useState(false);
  const [sessionError, setSessionError] = useState<string | null>(null);

  // Session state is mutable and off the render path (a token roll must not
  // re-render); the follower ref lets a new turn replace the previous stream.
  const tokenRef = useRef<string | null>(null);
  const conversationRef = useRef<string | null>(null);
  const followerRef = useRef<RunFollower | null>(null);

  useEffect(() => () => followerRef.current?.close(), []);

  const ensureSession = useCallback(async (): Promise<{ token: string; conversationId: string }> => {
    if (tokenRef.current && conversationRef.current) {
      return { token: tokenRef.current, conversationId: conversationRef.current };
    }
    const session = await createSession(apiBase, widgetId, loadVisitorId(widgetId));
    tokenRef.current = session.token;
    saveVisitorId(widgetId, session.visitorId);
    const conversationId = await openConversation(apiBase, widgetId, session.token);
    conversationRef.current = conversationId;
    return { token: session.token, conversationId };
  }, [apiBase, widgetId]);

  const send = useCallback(
    async (raw: string) => {
      const content = raw.trim();
      if (!content || sending) return;
      setSessionError(null);
      setChat((current) => appendUserMessage(current, content));
      setSending(true);
      try {
        const { token, conversationId } = await ensureSession();
        const result = await sendMessage(apiBase, widgetId, token, conversationId, content);
        if (result.token) tokenRef.current = result.token;
        followerRef.current?.close();
        followerRef.current = followRun(
          streamUrl(apiBase, widgetId, tokenRef.current ?? token, result.runId),
          { onEvent: (data) => setChat((current) => applyWidgetEvent(current, data)) },
        );
      } catch {
        setSessionError('Sorry — the assistant is unavailable right now. Please try again.');
        setChat((current) => ({ ...current, status: 'error' }));
      } finally {
        setSending(false);
      }
    },
    [apiBase, widgetId, ensureSession, sending],
  );

  const last = chat.messages[chat.messages.length - 1];
  const streamingAssistant = last?.role === 'assistant' && last.streaming === true;
  const showTyping =
    !sessionError &&
    (sending || chat.status === 'running' || chat.status === 'awaiting') &&
    !streamingAssistant;

  if (inline) {
    return (
      <Panel
        mode={mode}
        title={title}
        greeting={greeting}
        placeholder={placeholder}
        messages={chat.messages}
        showTyping={showTyping}
        error={sessionError ?? chat.error}
        sending={sending}
        onSend={send}
        onClose={null}
      />
    );
  }

  return (
    <>
      {open && (
        <Panel
          mode={mode}
          title={title}
          greeting={greeting}
          placeholder={placeholder}
          messages={chat.messages}
          showTyping={showTyping}
          error={sessionError ?? chat.error}
          sending={sending}
          onSend={send}
          onClose={() => setOpen(false)}
        />
      )}
      <button
        class="tt-launcher"
        aria-label={open ? 'Close chat' : `Open ${title}`}
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
      >
        <ChatIcon />
      </button>
    </>
  );
}

interface PanelProps {
  mode: WidgetMode;
  title: string;
  greeting: string;
  placeholder: string;
  messages: WidgetChatMessage[];
  showTyping: boolean;
  error: string | null;
  sending: boolean;
  onSend: (content: string) => void;
  onClose: (() => void) | null;
}

function Panel(props: PanelProps) {
  const scrollRef = useRef<HTMLDivElement>(null);
  const panelClass = `tt-panel tt-${props.mode}`;

  useEffect(() => {
    const el = scrollRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [props.messages, props.showTyping]);

  return (
    <div class={panelClass} role="dialog" aria-label={props.title}>
      <div class="tt-header">
        <span class="tt-title">{props.title}</span>
        {props.onClose && (
          <button class="tt-close" aria-label="Close" onClick={props.onClose}>
            ×
          </button>
        )}
      </div>
      <div class="tt-body" ref={scrollRef}>
        {props.messages.length === 0 ? (
          <p class="tt-greeting">{props.greeting}</p>
        ) : (
          <div class="tt-messages">
            {props.messages.map((message) =>
              message.role === 'user' ? (
                <div key={message.id} class="tt-msg tt-msg-user">
                  {message.content}
                </div>
              ) : (
                <AssistantMessage key={message.id} message={message} />
              ),
            )}
          </div>
        )}
        {props.showTyping && <TypingIndicator />}
        {props.error && <p class="tt-error">{props.error}</p>}
      </div>
      <Composer placeholder={props.placeholder} disabled={props.sending} onSend={props.onSend} />
    </div>
  );
}

function AssistantMessage({ message }: { message: WidgetChatMessage }) {
  // Assistant replies render as sanitized markdown (SEC-E4). A still-streaming
  // bubble shows the caret via CSS.
  const html = useMemo(() => renderMarkdown(message.content), [message.content]);
  return (
    <div
      class={`tt-msg tt-msg-assistant${message.streaming ? ' tt-streaming' : ''}`}
      dangerouslySetInnerHTML={{ __html: html }}
    />
  );
}

function TypingIndicator() {
  return (
    <div class="tt-typing" aria-label="Assistant is typing">
      <span></span>
      <span></span>
      <span></span>
    </div>
  );
}

interface ComposerProps {
  placeholder: string;
  disabled: boolean;
  onSend: (content: string) => void;
}

function Composer({ placeholder, disabled, onSend }: ComposerProps) {
  const [value, setValue] = useState('');
  const submit = () => {
    const content = value.trim();
    if (!content) return;
    onSend(content);
    setValue('');
  };
  return (
    <form
      class="tt-composer"
      onSubmit={(event) => {
        event.preventDefault();
        submit();
      }}
    >
      <textarea
        class="tt-input"
        rows={1}
        placeholder={placeholder}
        value={value}
        onInput={(event) => setValue((event.target as HTMLTextAreaElement).value)}
        onKeyDown={(event) => {
          if (event.key === 'Enter' && !event.shiftKey) {
            event.preventDefault();
            submit();
          }
        }}
      />
      <button class="tt-send" type="submit" aria-label="Send" disabled={disabled || value.trim() === ''}>
        <SendIcon />
      </button>
    </form>
  );
}

function ChatIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
      <path
        d="M21 11.5a8.38 8.38 0 0 1-8.5 8.5 8.5 8.5 0 0 1-3.8-.9L3 21l1.9-5.7A8.38 8.38 0 0 1 4 11.5 8.5 8.5 0 0 1 12.5 3 8.38 8.38 0 0 1 21 11.5z"
        stroke-linecap="round"
        stroke-linejoin="round"
      />
    </svg>
  );
}

function SendIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
      <path d="M22 2 11 13M22 2l-7 20-4-9-9-4 20-7z" stroke-linecap="round" stroke-linejoin="round" />
    </svg>
  );
}
