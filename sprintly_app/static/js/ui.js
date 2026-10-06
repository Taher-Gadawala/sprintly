// Sprintly UI helpers: styled confirm dialog + auto-dismissing toasts.
// No libraries. Forms opt in with data-confirm="Are you sure?" (see templates).
(function () {
  // ---------- confirm dialog (replaces the browser's ugly confirm() popup) ----------
  var dialog = document.createElement('dialog');
  dialog.className = 'confirm-dialog';
  dialog.innerHTML =
    '<form method="dialog">' +
    '<p class="confirm-text"></p>' +
    '<div class="confirm-actions">' +
    '<button value="cancel" class="btn btn-outline">Cancel</button>' +
    '<button value="ok" class="btn confirm-ok">Continue</button>' +
    '</div></form>';
  document.body.appendChild(dialog);
  var text = dialog.querySelector('.confirm-text');
  var okButton = dialog.querySelector('.confirm-ok');

  document.addEventListener('submit', function (event) {
    var form = event.target;
    var message = form.getAttribute && form.getAttribute('data-confirm');
    if (!message || form.dataset.confirmed === '1') { if (form.dataset) delete form.dataset.confirmed; return; }
    event.preventDefault();
    text.textContent = message;
    var dangerous = /^(delete|permanently)/i.test(message);
    okButton.className = 'btn confirm-ok ' + (dangerous ? 'btn-danger' : 'btn-primary');
    okButton.textContent = dangerous ? 'Yes, delete' : 'Yes, continue';
    var submitter = event.submitter;
    dialog.onclose = function () {
      if (dialog.returnValue !== 'ok') return;
      form.dataset.confirmed = '1';
      if (form.requestSubmit) form.requestSubmit(submitter); else form.submit();
    };
    dialog.returnValue = 'cancel';
    if (dialog.showModal) dialog.showModal(); else if (window.confirm(message)) { form.dataset.confirmed = '1'; form.submit(); }
  }, true);

  // ---------- toasts: flash messages fade out by themselves ----------
  document.querySelectorAll('.toast').forEach(function (toast) {
    var seconds = toast.classList.contains('toast-error') ? 10 : 5;
    var timer = setTimeout(dismiss, seconds * 1000);
    function dismiss() { toast.classList.add('toast-hide'); setTimeout(function () { toast.remove(); }, 300); }
    toast.querySelector('.toast-close').addEventListener('click', function () { clearTimeout(timer); dismiss(); });
  });
})();

// ---------- show / hide password (eye icon) ----------
// Adds an eye button to EVERY password field on every page, so no template
// has to be edited when a new password field is added.
(function () {
  var EYE = '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M1 12s4-7 11-7 11 7 11 7-4 7-11 7S1 12 1 12z"/><circle cx="12" cy="12" r="3"/></svg>';
  var EYE_OFF = '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M17.94 17.94A10.94 10.94 0 0 1 12 19c-7 0-11-7-11-7a19.77 19.77 0 0 1 5.06-5.94"/><path d="M9.9 4.24A10.94 10.94 0 0 1 12 5c7 0 11 7 11 7a19.86 19.86 0 0 1-3.17 4.19"/><path d="M14.12 14.12a3 3 0 1 1-4.24-4.24"/><line x1="1" y1="1" x2="23" y2="23"/></svg>';

  function addToggle(input) {
    if (input.dataset.hasToggle) return;
    input.dataset.hasToggle = '1';
    var wrap = document.createElement('div');
    wrap.className = 'password-wrap';
    input.parentNode.insertBefore(wrap, input);
    wrap.appendChild(input);

    var button = document.createElement('button');
    button.type = 'button';
    button.className = 'password-toggle';
    button.setAttribute('aria-label', 'Show password');
    button.setAttribute('aria-pressed', 'false');
    button.innerHTML = EYE;
    button.addEventListener('click', function () {
      var show = input.type === 'password';
      input.type = show ? 'text' : 'password';          // only the look changes; nothing is stored or sent
      button.innerHTML = show ? EYE_OFF : EYE;
      button.setAttribute('aria-label', show ? 'Hide password' : 'Show password');
      button.setAttribute('aria-pressed', show ? 'true' : 'false');
    });
    wrap.appendChild(button);
  }

  function init() { document.querySelectorAll('input[type="password"]').forEach(addToggle); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
