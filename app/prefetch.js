// Starts the two first-screen data requests while the module graph is still loading.
// content_loader.js picks these promises up instead of fetching the same files again.
(function () {
  try {
    var urls = ['../data/seed_content.json', '../data/official/math/index.json'];
    var store = {};
    urls.forEach(function (url) {
      store[url] = fetch(url, {cache: 'no-cache'}).then(function (response) {
        if (!response.ok) throw new Error('HTTP ' + response.status);
        return response.json();
      });
      store[url].catch(function () {}); // a failure is reported by the loader's own retry
    });
    window.__vektorPrefetch = store;
  } catch (error) { /* old browser: the loader fetches normally */ }
})();

// Boot watchdog (task 65, live check 25.11.2026): on a flaky first visit a module of the app graph
// can fail to download (ERR_CONNECTION_RESET). The page then stays a silent static shell. A failed
// <script type="module"> fires `error` on its element, so show a plain notice with a reload button.
// Built with createElement/textContent only; classic script, allowed by the page CSP.
(function () {
  try {
    var shown = false;
    function showBootError() {
      if (shown || !document.body || document.body.dataset.appReady === 'true') return;
      shown = true;
      var box = document.createElement('div');
      box.className = 'boot-error';
      box.setAttribute('role', 'alert');
      var text = document.createElement('p');
      text.textContent = 'Частина застосунку не завантажилась — схоже, інтернет перервався. Перезавантаж сторінку: після першого повного завантаження AXON працює й офлайн.';
      var button = document.createElement('button');
      button.type = 'button';
      button.className = 'primary-button';
      button.textContent = 'Перезавантажити';
      button.addEventListener('click', function () { location.reload(); });
      box.appendChild(text); box.appendChild(button);
      document.body.appendChild(box);
      button.focus();
    }
    window.addEventListener('error', function (event) {
      var target = event && event.target;
      if (target && target.tagName === 'SCRIPT') {
        if (document.body) showBootError(); else document.addEventListener('DOMContentLoaded', showBootError);
      }
    }, true);
    window.__vektorBootError = showBootError;
  } catch (error) { /* never block the app because of the watchdog */ }
})();
