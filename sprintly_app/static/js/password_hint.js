// Live password hint (FS2101-313): shows weak / okay / strong and what is still missing.
// Same rules as passwords.py. The server check is the one that counts; this is only a help.
(function () {
  var MIN = 10, MAX = 128;
  var COMMON = ['password', 'passw0rd', 'p@ssw0rd', 'qwerty', 'welcome', 'letmein', 'admin', 'iloveyou',
                'sprintly', 'abc123', '123456', 'changeme', 'secret', 'monash'];

  function missing(pw) {
    var m = [];
    if (pw.length < MIN) m.push('at least ' + MIN + ' characters');
    if (!/[A-Z]/.test(pw)) m.push('an uppercase letter');
    if (!/[a-z]/.test(pw)) m.push('a lowercase letter');
    if (!/[0-9]/.test(pw)) m.push('a number');
    if (!/[^A-Za-z0-9]/.test(pw)) m.push('a special character');
    return m;
  }
  function isCommon(pw) {
    var root = pw.toLowerCase().replace(/^[^a-z]+|[^a-z]+$/g, '');
    return COMMON.indexOf(pw.toLowerCase()) !== -1 || COMMON.indexOf(root) !== -1;
  }
  function evaluate(pw) {
    if (!pw) return { level: 'empty', text: 'Use ' + MIN + '-' + MAX + ' characters with upper and lower case, a number and a special character.' };
    var m = missing(pw);
    if (pw.length > MAX) return { level: 'weak', text: 'Too long (maximum ' + MAX + ' characters).' };
    if (m.length) return { level: 'weak', text: 'Weak. Still needs: ' + m.join(', ') + '.' };
    if (isCommon(pw)) return { level: 'weak', text: 'Weak. That password is too common.' };
    if (pw.length >= 14) return { level: 'strong', text: 'Strong.' };
    return { level: 'okay', text: 'Okay. Longer is stronger.' };
  }

  function attach(input) {
    var box = document.createElement('div');
    box.className = 'pw-hint pw-empty';
    box.innerHTML = '<div class="pw-meter" aria-hidden="true"><span></span></div><p class="pw-text" aria-live="polite"></p>';
    var anchor = input.closest('.password-wrap') || input;
    anchor.insertAdjacentElement('afterend', box);
    var text = box.querySelector('.pw-text');
    function update() {
      var r = evaluate(input.value);
      box.className = 'pw-hint pw-' + r.level;
      text.textContent = r.text;
    }
    input.addEventListener('input', update);
    update();
  }

  function init() { document.querySelectorAll('input[data-password-rules]').forEach(attach); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
  if (typeof module !== 'undefined') module.exports = { evaluate: evaluate };
})();
