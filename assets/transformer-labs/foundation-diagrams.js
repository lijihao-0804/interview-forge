/* Runs before library-mermaid.js captures the source for its theme redraws. */
(() => {
  'use strict';
  const article = document.querySelector('.reader-body');
  if (!article || article.clientWidth > 560) return;

  for (const node of article.querySelectorAll('.mermaid-diagram .mermaid')) {
    const raw = node.textContent;
    // The author selects a second orientation only where a tall layout reads better.
    if (/^\s*%% narrow: TD\s*$/m.test(raw)) {
      node.textContent = raw.replace(/^(flowchart|graph)\s+LR\b/m, '$1 TD');
    } else if (/^\s*sequenceDiagram\b/.test(raw)) {
      const actors = raw.match(/^\s*(?:participant|actor)\s+/gm)?.length || 0;
      const sequence = {
        width: actors > 4 ? 66 : 82, height: 44, actorMargin: actors > 4 ? 10 : 18,
        wrap: true, wrapPadding: 6, diagramMarginX: 8, diagramMarginY: 8, messageMargin: 30
      };
      node.textContent = '%%{init: ' + JSON.stringify({sequence}) + '}%%\n' + raw;
    }
  }
})();
