// Adds the CSRF token to every POST form just before it is submitted.
// Works for forms that exist now AND forms added later, because it listens
// on the document instead of on each form.
document.addEventListener('submit', function (event) {
  var form = event.target;
  if (!form || (form.method || '').toLowerCase() !== 'post') return;
  if (form.querySelector('input[name="csrf_token"]')) return;
  var meta = document.querySelector('meta[name="csrf-token"]');
  if (!meta) return;
  var input = document.createElement('input');
  input.type = 'hidden';
  input.name = 'csrf_token';
  input.value = meta.content;
  form.appendChild(input);
}, true);
