// All widget CSS, scoped under `.tamtree-widget` and injected once into the
// host page. Kept as a string (not an external stylesheet) so the runtime
// makes zero external requests beyond the API (P8.1). Theming flows through the
// `--tt-accent` custom property set from the widget config.

export const WIDGET_STYLES = `
.tamtree-widget {
  --tt-accent: #1f6f43;
  --tt-fg: #1a1a1a;
  --tt-bg: #ffffff;
  --tt-muted: #6b6b6b;
  position: fixed;
  bottom: 20px;
  z-index: 2147483000;
  font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
  font-size: 14px;
  line-height: 1.5;
  color: var(--tt-fg);
}
.tamtree-widget.tt-right { right: 20px; }
.tamtree-widget.tt-left { left: 20px; }
.tamtree-widget * { box-sizing: border-box; }

.tamtree-widget .tt-launcher {
  width: 56px;
  height: 56px;
  border-radius: 50%;
  border: none;
  cursor: pointer;
  background: var(--tt-accent);
  color: #fff;
  box-shadow: 0 6px 20px rgba(0, 0, 0, 0.25);
  display: flex;
  align-items: center;
  justify-content: center;
  transition: transform 0.15s ease;
}
.tamtree-widget .tt-launcher:hover { transform: scale(1.05); }
.tamtree-widget .tt-launcher svg { width: 26px; height: 26px; }

.tamtree-widget .tt-panel {
  position: absolute;
  bottom: 72px;
  width: 360px;
  max-width: calc(100vw - 40px);
  height: 520px;
  max-height: calc(100vh - 120px);
  background: var(--tt-bg);
  border-radius: 14px;
  box-shadow: 0 12px 40px rgba(0, 0, 0, 0.28);
  display: flex;
  flex-direction: column;
  overflow: hidden;
}
.tamtree-widget.tt-right .tt-panel { right: 0; }
.tamtree-widget.tt-left .tt-panel { left: 0; }

.tamtree-widget .tt-header {
  background: var(--tt-accent);
  color: #fff;
  padding: 14px 16px;
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.tamtree-widget .tt-title { font-weight: 600; }
.tamtree-widget .tt-close {
  background: transparent;
  border: none;
  color: #fff;
  cursor: pointer;
  font-size: 20px;
  line-height: 1;
  padding: 0 4px;
}
.tamtree-widget .tt-body {
  flex: 1;
  padding: 16px;
  overflow-y: auto;
}
.tamtree-widget .tt-greeting { color: var(--tt-muted); }
`;
