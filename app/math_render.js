/** Render explicitly delimited inline/display LaTeX in learner-facing text. */
export function formatNumericOption(value) {
  return String(value).replace(/^-(?=\d)/, '−');
}

export function inlineFormulaTex(tex, display = false) {
  return display ? tex : tex.replace(/\\frac(?=\s*\{)/g, '\\dfrac');
}

// KaTeX (~270 KB) is loaded on the first screen that actually shows a formula,
// not at startup. renderMathIn() without a loaded KaTeX schedules the load and
// renders the same root once it is ready.
const KATEX_SRC = new URL('./vendor/katex/katex.min.js', import.meta.url).href;
const HAS_FORMULA = /\$(?:\$)?[^$\n]+\$\$?/;
let katexLoading = null;
export function ensureKatex(documentRef = globalThis.document) {
  if (globalThis.katex) return Promise.resolve(globalThis.katex);
  if (!documentRef?.createElement) return Promise.resolve(null);
  katexLoading ||= new Promise(resolve => {
    const script = documentRef.createElement('script');
    script.src = KATEX_SRC;
    script.async = true;
    script.onload = () => resolve(globalThis.katex || null);
    script.onerror = () => { katexLoading = null; resolve(null); };
    documentRef.head.append(script);
  });
  return katexLoading;
}

export function renderMathIn(root = document.body, katexApi = globalThis.katex) {
  if (!root) return 0;
  if (!katexApi) {
    // innerText skips hidden pages, so formulas on screens the learner has not opened do not trigger the load.
    // A display:none page still returns its text from innerText, so check visibility explicitly;
    // the page-change hook renders formulas once that screen is actually opened.
    if (root !== document.body && root.checkVisibility && !root.checkVisibility()) return 0;
    if (HAS_FORMULA.test(root.innerText ?? root.textContent ?? '')) ensureKatex().then(api => { if (api && root.isConnected !== false) renderMathIn(root, api); });
    return 0;
  }
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
    acceptNode(node) {
      if (!/\$(?:\$)?[^$\n]+\$\$?/.test(node.nodeValue || '')) return NodeFilter.FILTER_REJECT;
      if (node.parentElement?.closest('.katex,.math-rendered,script,style,textarea,input,code,pre')) return NodeFilter.FILTER_REJECT;
      return NodeFilter.FILTER_ACCEPT;
    }
  });
  const nodes = [];
  while (walker.nextNode()) nodes.push(walker.currentNode);
  let rendered = 0;
  for (const node of nodes) {
    const source = node.nodeValue;
    const fragment = document.createDocumentFragment();
    const pattern = /\$\$([\s\S]+?)\$\$|\$([^$\n]+?)\$/g;
    let cursor = 0, match;
    while ((match = pattern.exec(source))) {
      fragment.append(document.createTextNode(source.slice(cursor, match.index)));
      const display = match[1] !== undefined;
      const tex = inlineFormulaTex((display ? match[1] : match[2]).trim(), display);
      const holder = document.createElement(display ? 'div' : 'span');
      holder.className = 'math-rendered';
      try {
        holder.innerHTML = katexApi.renderToString(tex, {throwOnError: true, output: 'htmlAndMathml', displayMode: display, strict: 'error'});
      } catch (error) {
        console.warn('Помилка формули:', tex, error);
        holder.classList.add('math-render-error');
        holder.textContent = display ? `$$${tex}$$` : `$${tex}$`;
      }
      fragment.append(holder);
      cursor = pattern.lastIndex;
      rendered++;
    }
    fragment.append(document.createTextNode(source.slice(cursor)));
    node.replaceWith(fragment);
  }
  return rendered;
}

export function installMathRendering(documentRef = document, katexApi) {
  if (!documentRef.body || documentRef.body.dataset.mathObserver) return null;
  const api = () => katexApi || globalThis.katex;
  renderMathIn(documentRef.body, api());
  const observer = new MutationObserver(records => {
    for (const record of records) for (const node of record.addedNodes) {
      if (node.nodeType === Node.TEXT_NODE) renderMathIn(node.parentElement || documentRef.body, api());
      else if (node.nodeType === Node.ELEMENT_NODE && !node.closest('.math-rendered')) renderMathIn(node, api());
    }
  });
  observer.observe(documentRef.body, {childList: true, subtree: true});
  // A page that becomes visible may hold formulas rendered while it was hidden.
  documentRef.addEventListener('vektor:page', () => renderMathIn(documentRef.querySelector('.page.active') || documentRef.body, api()));
  // Off the critical path: fetch KaTeX when the browser is idle, so it is usually ready before the first formula.
  const idle = globalThis.requestIdleCallback || (fn => setTimeout(fn, 1500));
  // A few seconds after load, so it never competes with the first screen on a slow network.
  globalThis.addEventListener?.('load', () => setTimeout(() => idle(() => ensureKatex(documentRef), {timeout: 6000}), 4000), {once: true});
  documentRef.body.dataset.mathObserver = 'true';
  return observer;
}
