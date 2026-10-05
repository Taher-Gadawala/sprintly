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
