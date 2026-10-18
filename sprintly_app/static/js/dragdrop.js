// Drag a sprint card to the next or previous column (FS2101-367/368).
// The buttons on each card still work and are the keyboard and touch way to move a card.
// The server decides who may move what: this script only asks, and puts the card back if the answer is no.
(function () {
  var ORDER = ['todo', 'in_progress', 'in_review', 'completed'];
  var NAMES = { todo: 'To Do', in_progress: 'In progress', in_review: 'In review', completed: 'Completed' };
  var dragged = null, origin = null;

  // One step at a time, the same rule as the server (ALLOWED_MOVES in blueprints/tasks.py).
  function allowed(from, to) { return Math.abs(ORDER.indexOf(from) - ORDER.indexOf(to)) === 1; }
  function zones() { return Array.prototype.slice.call(document.querySelectorAll('[data-drop-stage]')); }
  function zoneOf(el) { return el && el.closest ? el.closest('[data-drop-stage]') : null; }

  function toast(message, kind) {
    var stack = document.querySelector('.toast-stack');
    if (!stack) {
      stack = document.createElement('div');
      stack.className = 'toast-stack';
      stack.setAttribute('role', 'status');
      stack.setAttribute('aria-live', 'polite');
      (document.querySelector('.container') || document.body).insertBefore(stack, (document.querySelector('.container') || document.body).firstChild);
    }
    var t = document.createElement('div');
    t.className = 'toast toast-' + (kind || 'success');
    var span = document.createElement('span');
    span.textContent = message;
    t.appendChild(span);
    stack.appendChild(t);
    setTimeout(function () { t.classList.add('toast-hide'); setTimeout(function () { t.remove(); }, 300); }, kind === 'error' ? 8000 : 3000);
  }

  function clearMarks() {
    zones().forEach(function (z) { z.classList.remove('drop-ok', 'drop-over'); });
    if (dragged) dragged.classList.remove('dragging');
  }

  function putBack(card, o) {
    o.parent.insertBefore(card, o.next && o.next.parentNode === o.parent ? o.next : null);
    card.setAttribute('data-stage', o.stage);
    updateCounts();
  }

  function updateCounts() {
    zones().forEach(function (z) {
      var count = z.querySelectorAll('.task-card').length;
      var badge = z.closest('.board-column') && z.closest('.board-column').querySelector('.col-count');
      if (badge) badge.textContent = count;
    });
  }

  // Buttons, links and form fields inside a card must keep working: never start a drag from them.
  document.addEventListener('mousedown', function (e) {
    var card = e.target.closest && e.target.closest('.task-card[data-task-id]');
    if (!card) return;
    var interactive = e.target.closest('a, button, input, textarea, select, summary, label');
    card.setAttribute('draggable', interactive ? 'false' : 'true');
  });
  document.addEventListener('mouseup', function () {
    document.querySelectorAll('.task-card[data-task-id]').forEach(function (c) { c.setAttribute('draggable', 'true'); });
  });

  document.addEventListener('dragstart', function (e) {
    var card = e.target.closest && e.target.closest('.task-card[data-task-id]');
    if (!card) return;
    dragged = card;
    origin = { parent: card.parentNode, next: card.nextSibling, stage: card.getAttribute('data-stage') };
    card.classList.add('dragging');
    e.dataTransfer.effectAllowed = 'move';
    e.dataTransfer.setData('text/plain', card.getAttribute('data-task-id'));
    zones().forEach(function (z) { if (allowed(origin.stage, z.getAttribute('data-drop-stage'))) z.classList.add('drop-ok'); });
  });

  document.addEventListener('dragover', function (e) {
    var zone = zoneOf(e.target);
    if (!dragged || !zone || !allowed(origin.stage, zone.getAttribute('data-drop-stage'))) return;
    e.preventDefault();                                   // this is what tells the browser "you may drop here"
    e.dataTransfer.dropEffect = 'move';
    zones().forEach(function (z) { z.classList.toggle('drop-over', z === zone); });
  });

  document.addEventListener('dragend', function () { clearMarks(); dragged = null; });

  document.addEventListener('drop', function (e) {
    var zone = zoneOf(e.target);
    if (!dragged || !zone) return;
    var to = zone.getAttribute('data-drop-stage');
    if (!allowed(origin.stage, to)) return;
    e.preventDefault();
    var card = dragged, o = origin;
    clearMarks();
    dragged = null;

    var empty = zone.querySelector('.empty-mini');       // "Nothing here yet" placeholder
    if (empty) empty.remove();
    zone.appendChild(card);                               // show the move at once ...
    card.setAttribute('data-stage', to);
    updateCounts();

    var meta = document.querySelector('meta[name="csrf-token"]');
    fetch(card.getAttribute('data-move-url'), {          // ... and ask the server to make it real
      method: 'POST',
      credentials: 'same-origin',
      headers: {
        'Content-Type': 'application/x-www-form-urlencoded',
        'X-CSRF-Token': meta ? meta.content : '',
        'X-Requested-With': 'fetch',
        'Accept': 'application/json'
      },
      body: 'to=' + encodeURIComponent(to)
    }).then(function (resp) {
      return resp.json().then(function (data) { return { ok: resp.ok && data.ok, data: data, status: resp.status }; },
                              function () { return { ok: false, data: {}, status: resp.status }; });
    }).then(function (res) {
      if (res.ok) {
        card.classList.add('drop-saved');
        toast('Moved to ' + NAMES[to] + '.', 'success');
        // Bring the buttons, counts and percentages up to date (FS2101-381). On the board this swaps in
        // the fresh columns with no reload; on pages with charts it reloads and keeps the scroll position.
        if (window.sprintlyRefreshBoard) {
          window.sprintlyRefreshBoard().catch(function () { setTimeout(window.sprintlyReloadKeepingScroll, 700); });
        } else {
          setTimeout(function () {
            if (window.sprintlyKeepScroll) window.sprintlyKeepScroll();
            window.location.reload();
          }, 700);
        }
      } else {
        putBack(card, o);
        toast(res.data.error || (res.status === 403 ? 'You are not allowed to move this task.' : 'That move did not work. The card was put back.'), 'error');
      }
    }).catch(function () {
      putBack(card, o);
      toast('Could not reach the server. The card was put back.', 'error');
    });
  });
})();
