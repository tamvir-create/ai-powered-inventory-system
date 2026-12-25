/* Users view (Admin only): list, add, edit, activate or deactivate users. */

const UsersPage = (() => {
  const ROLES = [
    ['INVENTORY_OFFICER', 'Inventory Officer'],
    ['INVENTORY_MANAGER', 'Inventory Manager'],
    ['ADMIN', 'Admin'],
  ];

  const ROLE_BADGE = { ADMIN: 'blue', INVENTORY_MANAGER: 'green', INVENTORY_OFFICER: 'gray' };

  async function render(el) {
    el.innerHTML = Ui.loading();
    const users = await Api.get('/auth/users');
    const me = Api.user();

    el.innerHTML = `
      ${Ui.pageHeader({
        eyebrow: 'ADMINISTRATION',
        title: 'Users',
        subtitle: 'Create factory accounts and control who can record, approve or administer stock.',
        right: '<button class="btn btn-brand" id="user-add-btn" type="button"><i class="bi bi-plus-lg me-1"></i> Add user</button>',
      })}
      <div class="section-card">
        <div class="section-head">
          <h2 class="section-title">Factory accounts</h2>
          <span class="cell-sub">${users.length} user${users.length === 1 ? '' : 's'}</span>
        </div>
        ${usersTable(users, me)}
      </div>`;

    el.querySelector('#user-add-btn').addEventListener('click', () => openUserModal(null, el));
    el.querySelector('#user-table').addEventListener('click', (event) => {
      const editBtn = event.target.closest('[data-user-edit]');
      if (editBtn) {
        const user = users.find((u) => String(u.user_id) === editBtn.dataset.userEdit);
        if (user) openUserModal(user, el);
      }
    });
  }

  function usersTable(users, me) {
    if (!users.length) return Ui.empty('bi-people', 'No users yet');
    const rows = users.map((u) => {
      const isSelf = u.user_id === me.user_id;
      return `
        <tr>
          <td>
            <div class="cell-main">${Ui.esc(u.full_name)}${isSelf ? ' <span class="badge-soft gray">You</span>' : ''}</div>
            <div class="cell-sub">@${Ui.esc(u.username)}</div>
          </td>
          <td class="text-muted-2">${u.email ? Ui.esc(u.email) : '—'}</td>
          <td><span class="badge-soft ${ROLE_BADGE[u.role] || 'gray'}">${Ui.esc(Ui.roleLabel(u.role))}</span></td>
          <td><span class="badge-soft ${u.is_active ? 'green' : 'red'}">${u.is_active ? 'Active' : 'Inactive'}</span></td>
          <td>
            <button class="btn-link-soft" type="button" data-user-edit="${u.user_id}"><i class="bi bi-pencil"></i> Edit</button>
          </td>
        </tr>`;
    }).join('');
    return `
      <div class="table-wrap" id="user-table">
        <table class="table-clean">
          <thead><tr><th>User</th><th>Email</th><th>Role</th><th>Status</th><th>Action</th></tr></thead>
          <tbody>${rows}</tbody>
        </table>
      </div>`;
  }

  function openUserModal(user, el) {
    const isEdit = Boolean(user);
    const v = (key, fallback = '') => (isEdit && user[key] !== null && user[key] !== undefined ? user[key] : fallback);

    const body = `
      <form id="user-form" novalidate>
        <div class="inline-alert red d-none mb-3" id="user-form-error" role="alert"></div>
        <div class="row g-3">
          <div class="col-md-6">
            <label class="form-label" for="u-fullname">Full name</label>
            <input class="form-control" id="u-fullname" maxlength="120" value="${Ui.esc(v('full_name'))}" required>
          </div>
          <div class="col-md-6">
            <label class="form-label" for="u-username">Username</label>
            <input class="form-control" id="u-username" maxlength="60" value="${Ui.esc(v('username'))}" ${isEdit ? 'disabled' : 'required'}>
            ${isEdit ? '<div class="cell-sub mt-1">Username cannot be changed.</div>' : ''}
          </div>
          <div class="col-md-6">
            <label class="form-label" for="u-email">Email (optional)</label>
            <input class="form-control" id="u-email" type="email" maxlength="160" value="${Ui.esc(v('email'))}" placeholder="name@factory.local">
          </div>
          <div class="col-md-6">
            <label class="form-label" for="u-role">Role</label>
            <select class="form-select" id="u-role">
              ${ROLES.map(([value, label]) => `<option value="${value}" ${v('role', 'INVENTORY_OFFICER') === value ? 'selected' : ''}>${label}</option>`).join('')}
            </select>
          </div>
          <div class="col-md-6">
            <label class="form-label" for="u-password">${isEdit ? 'New password (optional)' : 'Password'}</label>
            <input class="form-control" id="u-password" type="password" maxlength="72" autocomplete="new-password"
                   placeholder="${isEdit ? 'Leave empty to keep current' : 'At least 8 characters'}">
          </div>
          ${isEdit ? `
          <div class="col-md-6 d-flex align-items-end">
            <div class="form-check mb-2">
              <input class="form-check-input" type="checkbox" id="u-active" ${user.is_active ? 'checked' : ''}>
              <label class="form-check-label" for="u-active">Active account</label>
            </div>
          </div>` : ''}
        </div>
        <div class="cell-sub mt-3">
          Officer: records receipts, issues, returns, counts and corrections. Manager: also approves stock changes and reviews counts. Admin: manages users, materials and has read-only access to transactions.
        </div>
      </form>`;

    const footer = `
      <button type="button" class="btn btn-ghost" data-bs-dismiss="modal">Cancel</button>
      <button type="submit" form="user-form" class="btn btn-brand" id="u-save">${isEdit ? 'Save changes' : 'Create user'}</button>`;

    Ui.openModal({ title: isEdit ? 'Edit user' : 'Add user', body, footer });

    document.getElementById('user-form').addEventListener('submit', async (event) => {
      event.preventDefault();
      const errorBox = document.getElementById('user-form-error');
      errorBox.classList.add('d-none');

      const fullName = document.getElementById('u-fullname').value.trim();
      const username = document.getElementById('u-username').value.trim();
      const email = document.getElementById('u-email').value.trim();
      const role = document.getElementById('u-role').value;
      const password = document.getElementById('u-password').value;

      const problems = [];
      if (fullName.length < 2) problems.push('Full name must be at least 2 characters.');
      if (!isEdit && username.length < 3) problems.push('Username must be at least 3 characters.');
      if (!isEdit && password.length < 8) problems.push('Password must be at least 8 characters.');
      if (isEdit && password && password.length < 8) problems.push('New password must be at least 8 characters.');
      if (email && !email.includes('@')) problems.push('Email must contain "@".');
      if (problems.length) {
        errorBox.innerHTML = `<i class="bi bi-exclamation-circle"></i><div>${problems.map(Ui.esc).join('<br>')}</div>`;
        errorBox.classList.remove('d-none');
        return;
      }

      const saveBtn = document.getElementById('u-save');
      Ui.buttonBusy(saveBtn, true, 'Saving…');
      try {
        if (isEdit) {
          const payload = { full_name: fullName, email: email || null, role, is_active: document.getElementById('u-active').checked };
          if (password) payload.password = password;
          await Api.patch(`/auth/users/${user.user_id}`, payload);
          Ui.toast('User updated.');
        } else {
          await Api.post('/auth/users', { full_name: fullName, username, email: email || null, password, role });
          Ui.toast('User created.');
        }
        Ui.closeModal();
        await render(el);
      } catch (err) {
        errorBox.innerHTML = `<i class="bi bi-exclamation-circle"></i><div>${Ui.esc(err.message)}</div>`;
        errorBox.classList.remove('d-none');
        Ui.buttonBusy(saveBtn, false);
      }
    });
  }

  return { render };
})();
