/* Login screen */

const LoginPage = (() => {
  let bound = false;

  function init() {
    if (bound) return;
    bound = true;

    const form = document.getElementById('login-form');
    const username = document.getElementById('login-username');
    const password = document.getElementById('login-password');
    const errorBox = document.getElementById('login-error');
    const submit = document.getElementById('login-submit');
    const toggle = document.getElementById('toggle-password');
    const eye = toggle.querySelector('i');

    toggle.addEventListener('click', () => {
      const show = password.type === 'password';
      password.type = show ? 'text' : 'password';
      eye.className = show ? 'bi bi-eye-slash' : 'bi bi-eye';
      toggle.setAttribute('aria-label', show ? 'Hide password' : 'Show password');
      password.focus();
    });

    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      errorBox.classList.add('d-none');
      const user = username.value.trim();
      const pass = password.value;
      if (!user || !pass) {
        showError('Enter your username and password.');
        (!user ? username : password).focus();
        return;
      }
      Ui.buttonBusy(submit, true, 'Signing in…');
      try {
        await Api.login(user, pass);
        password.value = '';
        location.hash = '#/dashboard';
      } catch (err) {
        showError(err.message || 'Sign in failed. Try again.');
        password.select();
      } finally {
        Ui.buttonBusy(submit, false);
      }
    });

    function showError(message) {
      errorBox.textContent = message;
      errorBox.classList.remove('d-none');
    }
  }

  return { init };
})();
