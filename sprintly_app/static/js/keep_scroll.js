// Keep the page where it was after a card is moved (FS2101-381).
// Moving a card (drag and drop or a move button) reloads the board. Without this script the
// reloaded page opens at the top and people have to scroll back down to the sprint columns.
// Before the reload we remember the scroll position; after it we put the page back, but only
// when it is the same address and only within a few seconds. If the browser blocks storage,
// nothing breaks: the page just opens at the top as before.
(function () {
  var KEY = 'sprintly-keep-scroll';
  var MAX_AGE_MS = 10000;

  function here() { return window.location.pathname + window.location.search; }

  function boxes() { return Array.prototype.slice.call(document.querySelectorAll('.scrumboard, .board-column-body')); }

  function save() {
    try {
      window.sessionStorage.setItem(KEY, JSON.stringify({
        page: here(),
        x: window.scrollX,
        y: window.scrollY,
        boxes: boxes().map(function (b) { return [b.scrollLeft, b.scrollTop]; }),
        at: Date.now()
      }));
    } catch (e) { /* storage blocked: nothing to remember */ }
  }

  function restore() {
    var saved = null;
    try {
      saved = JSON.parse(window.sessionStorage.getItem(KEY) || 'null');
      window.sessionStorage.removeItem(KEY);
    } catch (e) { return; }
    if (!saved || saved.page !== here() || Date.now() - saved.at > MAX_AGE_MS) return;
    boxes().forEach(function (b, i) {
      if (saved.boxes && saved.boxes[i]) { b.scrollLeft = saved.boxes[i][0]; b.scrollTop = saved.boxes[i][1]; }
    });
    window.scrollTo(saved.x || 0, saved.y || 0);
  }

  // The move buttons are normal POST forms that come back to the same page.
  document.addEventListener('submit', function (e) {
    var form = e.target;
    if (form && (form.method || '').toLowerCase() === 'post' && form.hasAttribute('data-keep-scroll')) save();
  }, true);

  // dragdrop.js calls this just before it reloads the page.
  window.sprintlyKeepScroll = save;

  if (document.readyState === 'complete') restore();
  else window.addEventListener('load', restore);
})();
