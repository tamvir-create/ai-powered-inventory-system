/* App shell, hash router, access guards and boot. */

const App = (() => {
  const ROUTES = {
    dashboard: { title: 'Dashboard', page: () => DashboardPage },
    inventory: { title: 'Inventory', page: () => InventoryPage },
    transactions: { title: 'Store Transactions', page: () => TransactionsPage },
    ai: { title: 'AI & Approval Center', page: () => AiPage },
    users: { title: 'Users', page: () => UsersPage, adminOnly: true },
  };

  let currentRoute = null;

  function parseRoute() {
    return (location.hash || '').replace(/^#\/?/, '').split('?')[0];
  }

  function showLogin() {
    document.getElementById('app-view').classList.add('d-none');
    const login = document.getElementById('login-view');
    login.classList.remove('d-none');
    LoginPage.init();
    closeSidebar();
    currentRoute = null;
    const username = document.getElementById('login-username');
    if (username) username.focus();
  }

  function showApp(user) {
    document.getElementById('login-view').classList.add('d-none');
    document.getElementById('app-view').classList.remove('d-none');
    document.getElementById('role-chip-text').textContent = Ui.roleLabel(user.role);
    document.getElementById('nav-users').classList.toggle('d-none', user.role !== 'ADMIN');
  }

  function setActiveNav(route) {
    document.querySelectorAll('.side-nav a').forEach((a) => {
      a.classList.toggle('active', a.dataset.route === route);
      if (a.dataset.route === route) a.setAttribute('aria-current', 'page');
      else a.removeAttribute('aria-current');
    });
    const meta = ROUTES[route];
    document.getElementById('crumb-page').textContent = meta ? meta.title : '';
    document.title = `${meta ? meta.title : 'Workspace'} · Smart Woven Pants Factory`;
  }

  async function route() {
    const requested = parseRoute();
    const user = Api.user();

    if (!user) {
      showLogin();
      return;
    }
    if (!requested || requested === 'login') {
      location.replace('#/dashboard');
      return;
    }
    const meta = ROUTES[requested];
    if (!meta) {
      location.replace('#/dashboard');
      return;
    }
    if (meta.adminOnly && user.role !== 'ADMIN') {
      Ui.toast('The Users page is only available to Admin accounts.', 'warning');
      location.replace('#/dashboard');
      return;
    }

    showApp(user);
    setActiveNav(requested);
    closeSidebar();
    currentRoute = requested;

    const host = document.getElementById('page');
    const container = document.createElement('div');
    host.replaceChildren(container);
    host.scrollTop = 0;
    window.scrollTo({ top: 0 });

    try {
      await meta.page().render(container);
    } catch (err) {
      if (currentRoute === requested) {
        container.innerHTML = Ui.errorBlock(err.message || 'Could not load this page.');
      }
    }
  }

  function openSidebar() {
    document.getElementById('sidebar').classList.add('open');
    document.getElementById('sidebar-backdrop').classList.add('show');
  }

  function closeSidebar() {
    document.getElementById('sidebar').classList.remove('open');
    document.getElementById('sidebar-backdrop').classList.remove('show');
  }

  async function signOut() {
    await Api.logout();
    Ui.toast('Signed out.');
    location.hash = '#/login';
    showLogin();
  }

  function bindShell() {
    document.getElementById('signout-btn').addEventListener('click', signOut);
    document.getElementById('menu-btn').addEventListener('click', openSidebar);
    document.getElementById('sidebar-backdrop').addEventListener('click', closeSidebar);

    document.querySelectorAll('.side-nav a').forEach((link) => {
      link.addEventListener('click', closeSidebar);
    });

    window.addEventListener('hashchange', route);

    // Clear any open modal when the page changes.
    window.addEventListener('hashchange', () => {
      const modalEl = document.getElementById('app-modal');
      if (modalEl.classList.contains('show')) Ui.closeModal();
    });

    // Escape closes the mobile sidebar.
    document.addEventListener('keydown', (event) => {
      if (event.key === 'Escape') closeSidebar();
    });
  }

  function start() {
    bindShell();
    route();
  }

  document.addEventListener('DOMContentLoaded', start);

  return { route };
})();
