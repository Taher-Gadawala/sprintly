// Keyboard and screen-reader support for the popups (FS2101-329).
// The popups are <details class="disclosure"> elements with a .modal-box inside. This file adds what a real
// dialog needs: a name and role, focus moved into it when it opens, Tab kept inside it, Esc to close it,
// and focus handed back to the button that opened it.
(function () {
  var FOCUSABLE = 'a[href], button:not([disabled]), input:not([disabled]):not([type="hidden"]), select:not([disabled]), ' +
                  'textarea:not([disabled]), summary, [tabindex]:not([tabindex="-1"])';

  function isPopup(node) {
    return node && node.matches && node.matches('details.disclosure') && node.querySelector(':scope > .modal-backdrop');
  }

  function openPopups() {
    return Array.prototype.filter.call(document.querySelectorAll('details.disclosure[open]'), isPopup);
  }

  function visible(el) {
    return !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length);
  }

  function inside(box) {
    return Array.prototype.filter.call(box.querySelectorAll(FOCUSABLE), visible);
  }

  function nameOf(details) {
    var summary = details.querySelector(':scope > summary');
    var text = summary ? summary.textContent.replace(/^[+\s]+/, '').replace(/\s+/g, ' ').trim() : '';
    return text || 'Dialog';
  }

  function prepare(details) {
    var box = details.querySelector('.modal-box');
    if (!box || box.getAttribute('role')) return box;
    box.setAttribute('role', 'dialog');
    box.setAttribute('aria-modal', 'true');
    box.setAttribute('aria-label', nameOf(details));
    box.setAttribute('tabindex', '-1');
    return box;
  }

  // The toggle event does not bubble, so listen in the capture phase.
  document.addEventListener('toggle', function (event) {
    var details = event.target;
    if (!isPopup(details)) return;
    var box = prepare(details);
    var summary = details.querySelector(':scope > summary');
    if (details.open) {
      var first = box.querySelector('input:not([type="hidden"]):not([disabled]), select:not([disabled]), textarea:not([disabled])') ||
                  Array.prototype.filter.call(box.querySelectorAll('button:not(.modal-close)'), visible)[0] || box;
      first.focus();
    } else if (summary && (document.activeElement === document.body || details.contains(document.activeElement))) {
      summary.focus();                         // back to the button that opened it
    }
  }, true);

  document.addEventListener('keydown', function (event) {
    if (document.querySelector('dialog[open]')) return;          // the confirm dialog handles its own keys
    var popups = openPopups();
    if (!popups.length) return;
    var top = popups[popups.length - 1];
    if (event.key === 'Escape') {
      event.preventDefault();
      top.removeAttribute('open');
      return;
    }
    if (event.key === 'Tab') {
      var items = inside(top.querySelector('.modal-box'));
      if (!items.length) return;
      var firstItem = items[0], lastItem = items[items.length - 1];
      if (event.shiftKey && (document.activeElement === firstItem || !top.contains(document.activeElement))) {
        event.preventDefault(); lastItem.focus();
      } else if (!event.shiftKey && document.activeElement === lastItem) {
        event.preventDefault(); firstItem.focus();
      } else if (!top.contains(document.activeElement)) {
        event.preventDefault(); firstItem.focus();
      }
    }
  });
})();
