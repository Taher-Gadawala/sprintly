// Move cards on the board without reloading the page (FS2101-381).
// After a move is saved, this script fetches the board page again in the background and swaps in
// the parts marked data-live (the columns and the sprint summary), so buttons, counts and
// percentages are exactly what the server says, with no flicker and no jump in scroll position.
// Pages without data-live parts (for example the sprint page with its charts) keep the old
// behaviour: a normal reload that comes back at the same place (keep_scroll.js).
(function () {
  function liveParts(doc) { return Array.prototype.slice.call(doc.querySelectorAll('[data-live]')); }
  // Everything that scrolls on its own: the row of columns (sideways) and each column body.
  // querySelectorAll does not include the element itself, so the row is added first by hand.
  function scrollers(root) {
    var SCROLLS = '.scrumboard, .board-column-body';
    var list = Array.prototype.slice.call(root.querySelectorAll(SCROLLS));
    if (root.matches && root.matches(SCROLLS)) list.unshift(root);
    return list;
  }

  function toast(message, kind) {
    var stack = document.querySelector('.toast-stack');
    if (!stack) {
      var host = document.querySelector('.container') || document.body;
      stack = document.createElement('div');
      stack.className = 'toast-stack';
      stack.setAttribute('role', 'status');
      stack.setAttribute('aria-live', 'polite');
      host.insertBefore(stack, host.firstChild);
    }
    var t = document.createElement('div');
    t.className = 'toast toast-' + (kind || 'success');
    var span = document.createElement('span');
    span.textContent = message;
    t.appendChild(span);
    stack.appendChild(t);
    setTimeout(function () { t.classList.add('toast-hide'); setTimeout(function () { t.remove(); }, 300); }, kind === 'error' ? 8000 : 3000);
  }

  // Fetch this page again and swap in its data-live parts. Rejects if the page has none,
  // so the caller can fall back to a normal reload.
  function refreshBoard() {
    if (!liveParts(document).length) return Promise.reject(new Error('no live parts'));
    return fetch(window.location.href, { credentials: 'same-origin', headers: { 'Accept': 'text/html' } })
      .then(function (resp) { if (!resp.ok) throw new Error('HTTP ' + resp.status); return resp.text(); })
      .then(function (html) {
        var fresh = new DOMParser().parseFromString(html, 'text/html');
        liveParts(document).forEach(function (old) {
          var name = old.getAttribute('data-live');
          var next = fresh.querySelector('[data-live="' + name + '"]');
          if (!next) { old.remove(); return; }
          var keep = scrollers(old).map(function (el) { return [el.scrollLeft, el.scrollTop]; });
          var adopted = document.importNode(next, true);
          old.replaceWith(adopted);
          scrollers(adopted).forEach(function (el, i) {        // the columns stay scrolled where they were
            if (keep[i]) { el.scrollLeft = keep[i][0]; el.scrollTop = keep[i][1]; }
          });
        });
      });
  }

  function reloadKeepingScroll() {
    if (window.sprintlyKeepScroll) window.sprintlyKeepScroll();
    window.location.reload();
  }

  window.sprintlyRefreshBoard = refreshBoard;
  window.sprintlyReloadKeepingScroll = reloadKeepingScroll;

  // The move buttons (Start, Send to review, ...) on a page with live parts: send the move in the
  // background instead of a full page submit. Without JavaScript they still work as normal forms.
  document.addEventListener('submit', function (e) {
    var form = e.target;
    if (e.defaultPrevented || !form || !form.hasAttribute('data-keep-scroll') || !liveParts(document).length) return;
    e.preventDefault();
    var movedCard = form.closest('.task-card');
    var taskId = movedCard && movedCard.getAttribute('data-task-id');
    var buttons = form.querySelectorAll('button');
    buttons.forEach(function (b) { b.disabled = true; });
    var meta = document.querySelector('meta[name="csrf-token"]');
    fetch(form.action, {
      method: 'POST',
      credentials: 'same-origin',
      headers: {
        'X-CSRF-Token': meta ? meta.content : '',
        'X-Requested-With': 'fetch',
        'Accept': 'application/json'
      },
      body: new FormData(form)
    }).then(function (resp) {
      return resp.json().then(function (data) { return { ok: resp.ok && data.ok, data: data, status: resp.status }; },
        function () { return { ok: false, data: {}, status: resp.status }; });
    }).then(function (res) {
      if (!res.ok) {
        buttons.forEach(function (b) { b.disabled = false; });
        toast(res.data.error || (res.status === 403 ? 'You are not allowed to move this task.' : 'That move did not work.'), 'error');
        return;
      }
      return refreshBoard().then(function () {
        toast('Task moved.', 'success');
        // Keyboard users: put focus back on the moved card, which now has new buttons.
        var card = taskId && document.querySelector('.task-card[data-task-id="' + taskId + '"]');
        var target = card && (card.querySelector('.actions button') || card);
        if (target) { if (target === card) card.setAttribute('tabindex', '-1'); target.focus({ preventScroll: true }); }
      }, reloadKeepingScroll);
    }).catch(function () {
      buttons.forEach(function (b) { b.disabled = false; });
      toast('Could not reach the server. Nothing was changed.', 'error');
    });
  });
})();