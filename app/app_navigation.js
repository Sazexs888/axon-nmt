// Extracted from app.js (task 66, stage 3). Shared app state and helpers come through `ctx`
// (live getters/setters defined in app.js), so behaviour is unchanged.
import {$, $$} from './dom.js';
import {pageNames} from './app_state.js';
import {renderProfile} from './appearance.js';

export function createNavigation(ctx) {
  async function openSubjectHub(subjectId) {
    const subject = ctx.getSubject(subjectId);
    const epoch = ctx.navEpoch;
    if (!subject || !await ctx.ensureSubjectOfficialContent(subjectId) || epoch !== ctx.navEpoch) return;
    ctx.selectedSubject = subjectId;
    ctx.renderTopics();
    $('#subject-hub-topic-list').innerHTML = $('#topic-list').innerHTML;
    ctx.subjectHubView.render(subject);
    navigate('subject-hub');
  }

  function syncSidebar() {
    const open = $('#sidebar').classList.contains('open');
    $('#sidebar').inert = ctx.isNarrow() && !open;
    $('#mobile-menu').setAttribute('aria-expanded', String(open));
  }

  function performNavigation(page) {
    if ((page === 'cards' || page === 'vocab' || page === 'search') && !ctx.content.englishVocabulary?.loaded && !ctx.state.pilot?.enabled) void ctx.ensureEnglishVocabularyContent().then(ok => { if (ok && page === 'vocab' && $('#page-vocab')?.classList.contains('active')) ctx.vocabView?.open(); });
    if (page !== 'cards' && page !== 'vocab') ctx.stopCardGame();
    const moreMenu = $('#more-menu');
    if (moreMenu?.open) moreMenu.close();
    if (!ctx.handlingLocation) {
      let hash = `#/${page}`;
      if (page === 'subject-hub') hash += `/${encodeURIComponent(ctx.selectedSubject)}`;
      if (page === 'lesson' && ctx.lessonView?.topicId) hash += `/${encodeURIComponent(ctx.lessonView.topicId)}?step=${ctx.lessonView.step || 0}`;
      if (page === 'diagnostic' && ctx.activeDiagnosticHypothesis) hash += `/${encodeURIComponent(ctx.activeDiagnosticHypothesis)}`;
      if (location.hash !== hash) history.pushState({page}, '', hash);
    }
    $$('.page').forEach(p => p.classList.toggle('active', p.id === `page-${page}`));
    document.dispatchEvent(new CustomEvent('vektor:page', {detail:{page}}));
    const navPage = page === 'subject-hub' ? 'subjects' : page === 'placement' ? 'diagnostics' : page;
    $$('.nav-item[data-page]').forEach(b => { const on = b.dataset.page === navPage; b.classList.toggle('active', on); if (on) b.setAttribute('aria-current', 'page'); else b.removeAttribute('aria-current'); });
    $$('.bottom-nav [data-page]').forEach(b => { if (b.dataset.page === navPage) b.setAttribute('aria-current', 'page'); else b.removeAttribute('aria-current'); });
    // The hub crumb names the subject itself: «Предмет» alone does not tell where you are.
    $('#page-crumb').textContent = (page === 'subject-hub' && ctx.getSubject(ctx.selectedSubject)?.title) || pageNames[page] || 'Головна';
    const heading = $(`#page-${page} h1`);
    if (heading && 'IntersectionObserver' in window) {
      ctx.titleObserver?.disconnect();
      ctx.titleObserver = new IntersectionObserver(([entry]) => $('.topbar')?.classList.toggle('title-compact', !entry.isIntersecting), {rootMargin:'-66px 0px 0px 0px'});
      ctx.titleObserver.observe(heading);
    } else $('.topbar')?.classList.remove('title-compact');
    if (heading) { heading.tabIndex = -1; heading.focus({preventScroll: true}); }
    document.title = `${heading?.textContent?.trim() || pageNames[page] || 'AXON'} · AXON`;
    if (page !== 'lesson') ctx.lessonView = null;
    const focusWasInMenu = $('#sidebar').contains(document.activeElement);
    $('#sidebar').classList.remove('open');
    syncSidebar();
    // On the narrow layout the menu closes and becomes inert, so move focus to the new page heading.
    if (focusWasInMenu && ctx.isNarrow()) { const h = $(`#page-${page} h1`); if (h) { h.tabIndex = -1; h.focus({preventScroll: true}); } }
    if (page === 'subjects') ctx.renderTopics();
    if (page === 'course') void ctx.courseView.start(ctx.selectedSubject);
    if (page === 'subject-hub') {
      ctx.renderTopics();
      $('#subject-hub-topic-list').innerHTML = $('#topic-list').innerHTML;
      ctx.subjectHubView.render(ctx.getSubject(ctx.selectedSubject));
    }
    if (page === 'practice' && !ctx.currentQuestion && !ctx.questionPool.length && !ctx.practiceStarting) ctx.startPractice(ctx.selectedSubject);
    if (page === 'home') ctx.updateDashboard();
    if (page === 'insights') ctx.updateDashboard();
    if (page === 'errors') { ctx.renderErrorLog(); void ctx.completeErrorLogContent(); }
    if (page === 'diagnostics') { ctx.renderDiagnosticCenter(); void ctx.ensureAllOfficialContent?.(); }
    if (page === 'search') void ctx.ensureAllOfficialContent?.();
    if (page === 'placement' && !ctx.placement?.hasRun()) { $('#placement-start').hidden = false; $('#placement-session').hidden = true; $('#placement-result').hidden = true; ctx.renderLastPlacement(); }
    if (page === 'cards') ctx.renderCards();
    if (page === 'vocab') ctx.vocabView?.open();
    if (page === 'summaries') ctx.renderSummaries($('#summary-filter')?.value || '');
    if (page === 'planner') ctx.renderPlanner();
    // Profile counters (streak, hours, answers) were painted once at start-up and went stale.
    if (page === 'settings') renderProfile(ctx.state);
    if (page === 'practice' && ctx.pendingReveal) { ctx.pendingReveal = false; ctx.revealQuestion(); }
    else window.scrollTo({top: 0, behavior: ctx.state.reduceMotion ? 'auto' : 'smooth'});
  }

  function motionIsReduced() {
    return Boolean(ctx.state.reduceMotion || window.matchMedia?.('(prefers-reduced-motion: reduce)').matches);
  }

  function navigate(page) {
    ctx.navEpoch++;
    const run = () => performNavigation(page);
    if (motionIsReduced()) { run(); return; }
    if (ctx.activeViewTransition) { run(); return; }
    document.body.dataset.navigationDirection = ctx.handlingLocation ? 'back' : 'forward';
    if (!document.startViewTransition) { run(); setTimeout(() => delete document.body.dataset.navigationDirection, 350); return; }
    try {
      const transition = document.startViewTransition(run);
      ctx.activeViewTransition = transition;
      transition.ready.catch(() => {});
      transition.finished.catch(() => {}).finally(() => {
        if (ctx.activeViewTransition === transition) ctx.activeViewTransition = null;
        delete document.body.dataset.navigationDirection;
      });
    } catch { ctx.activeViewTransition = null; run(); }
  }

  function applyLocationRoute() {
    const match = location.hash.match(/^#\/?([^/?]+)?(?:\/([^?]+))?(?:\?step=(\d+))?/);
    const candidate = match?.[1] || 'home';
    const page = Object.hasOwn(pageNames, candidate) ? candidate : 'home';
    let id = '';
    try { id = match?.[2] ? decodeURIComponent(match[2]) : ''; } catch { id = ''; }
    const step = Math.max(0, Number(match?.[3]) || 0);
    ctx.handlingLocation = true;
    try {
      if (page === 'lesson' && id) ctx.openLesson(id, step);
      else if (page === 'lesson') navigate('subjects');
      else if (page === 'diagnostic' && id) ctx.openDiagnostic(id);
      else if (page === 'diagnostic') navigate('diagnostics');
      else if (page === 'subject-hub' && id && ctx.getSubject(id)) { ctx.selectedSubject = id; void openSubjectHub(id); }
      else navigate(page);
    } finally { ctx.handlingLocation = false; }
  }

  // ---------- practice: learning mode and exam mode ----------
  function setMode(mode) { $$('[data-mode]').forEach(b => { const on = b.dataset.mode === mode; b.classList.toggle('selected', on); b.setAttribute('aria-pressed', String(on)); }); }

  return {openSubjectHub, syncSidebar, performNavigation, motionIsReduced, navigate, applyLocationRoute, setMode};
}
