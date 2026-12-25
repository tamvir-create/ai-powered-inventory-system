/* Inventory view: material records, filters, add/edit modal, lot detail. */

const InventoryPage = (() => {
  const state = {
    items: [],
    search: '',
    category: '',
    status: '',
    lotItemId: null,
    lots: [],
    lotsLoading: false,
    canWrite: false,
  };

  const CATEGORY_OPTIONS = [
    ['WOVEN_FABRIC', 'Woven Fabric'],
    ['SEWING_THREAD', 'Sewing Thread'],
    ['BUTTON', 'Button'],
    ['ZIPPER', 'Zipper'],
  ];

  async function render(el) {
    el.innerHTML = Ui.loading();
    state.canWrite = ['ADMIN', 'INVENTORY_MANAGER'].includes(Api.user().role);

    state.items = await Api.get('/items');
    const firstFabric = state.items.find((i) => i.category === 'WOVEN_FABRIC') || state.items[0];
    state.lotItemId = firstFabric ? firstFabric.item_id : null;
    state.lots = [];

    el.innerHTML = `
      ${Ui.pageHeader({
        eyebrow: 'MATERIAL CATALOG',
        title: 'Inventory',
        subtitle: 'Manage usable stock, minimum levels, and fabric lot details.',
        right: state.canWrite
          ? '<button class="btn btn-brand" id="inv-add-btn" type="button"><i class="bi bi-plus-lg me-1"></i> Add material</button>'
          : '<span class="role-chip"><i class="bi bi-eye"></i> View only</span>',
      })}

      <div class="row g-3 mb-3" id="inv-summary"></div>

      <div class="section-card mb-3">
        <div class="section-head">
          <h2 class="section-title">Material records</h2>
        </div>
        <div class="toolbar">
          <div class="search-box">
            <i class="bi bi-search"></i>
            <input class="form-control" id="inv-search" type="search" placeholder="Search by material or SKU" aria-label="Search materials">
          </div>
          <select class="form-select" id="inv-category" aria-label="Filter by category">
            <option value="">All categories</option>
            ${CATEGORY_OPTIONS.map(([v, l]) => `<option value="${v}">${l}</option>`).join('')}
          </select>
          <select class="form-select" id="inv-status" aria-label="Filter by stock status">
            <option value="">All stock statuses</option>
            <option value="low">Below minimum</option>
            <option value="healthy">Healthy</option>
          </select>
        </div>
        <div id="inv-table"></div>
        <div class="text-muted-2 mt-3" style="font-size:.8rem" id="inv-count"></div>
      </div>

      <div class="section-card" id="inv-lot-card"></div>`;

    el.querySelector('#inv-search').addEventListener('input', Ui.debounce((event) => {
      state.search = event.target.value.trim().toLowerCase();
      paintTable();
    }, 120));
    el.querySelector('#inv-category').addEventListener('change', (event) => {
      state.category = event.target.value;
      paintTable();
    });
    el.querySelector('#inv-status').addEventListener('change', (event) => {
      state.status = event.target.value;
      paintTable();
    });
    el.querySelector('#inv-table').addEventListener('click', async (event) => {
      const editBtn = event.target.closest('[data-edit]');
      if (editBtn) {
        event.stopPropagation();
        openItemModal(editBtn.dataset.edit, el);
        return;
      }
      const row = event.target.closest('[data-row]');
      if (row) {
        const id = Number(row.dataset.row);
        if (id !== state.lotItemId) {
          state.lotItemId = id;
          paintTable();
          paintLot();
          await loadLots();
        }
      }
    });
    const addBtn = el.querySelector('#inv-add-btn');
    if (addBtn) addBtn.addEventListener('click', () => openItemModal(null, el));

    paintSummary();
    paintTable();
    await loadLots();
  }

  function paintSummary(el) {
    const root = document.querySelector('#inv-summary');
    if (!root) return;
    const total = state.items.length;
    const low = state.items.filter((i) => i.is_low_stock).length;
    root.innerHTML = `
      <div class="col-12 col-lg-4">
        <div class="soft-card stat-card h-100">
          <span class="icon-chip"><i class="bi bi-grid-3x3-gap"></i></span>
          <div><div class="stat-label">Material records</div><div class="stat-value">${total}</div></div>
        </div>
      </div>
      <div class="col-6 col-lg-4">
        <div class="soft-card stat-card h-100">
          <span class="icon-chip ${low ? 'amber' : ''}"><i class="bi bi-exclamation-triangle"></i></span>
          <div><div class="stat-label">Below minimum</div><div class="stat-value">${low}</div></div>
        </div>
      </div>
      <div class="col-6 col-lg-4">
        <div class="soft-card stat-card h-100">
          <span class="icon-chip"><i class="bi bi-house-door"></i></span>
          <div><div class="stat-label">Warehouse</div><div class="stat-value">Main Store</div></div>
        </div>
      </div>`;
  }

  function filteredItems() {
    return state.items.filter((item) => {
      if (state.category && item.category !== state.category) return false;
      if (state.status === 'low' && !item.is_low_stock) return false;
      if (state.status === 'healthy' && item.is_low_stock) return false;
      if (state.search) {
        const hay = `${item.item_name} ${item.item_code}`.toLowerCase();
        if (!hay.includes(state.search)) return false;
      }
      return true;
    });
  }

  function paintTable() {
    const root = document.querySelector('#inv-table');
    const countEl = document.querySelector('#inv-count');
    if (!root) return;
    const rows = filteredItems();
    const total = state.items.length;

    if (!total) {
      root.innerHTML = Ui.empty('bi-box-seam', 'No materials yet', state.canWrite ? 'Use "Add material" to create the first record.' : 'An Admin or Inventory Manager can add materials.');
      if (countEl) countEl.textContent = 'Showing 0 of 0 pilot material records';
      return;
    }
    if (!rows.length) {
      root.innerHTML = Ui.empty('bi-search', 'No materials match the filters', 'Try a different search or clear the filters.');
      if (countEl) countEl.textContent = `Showing 0 of ${total} pilot material records`;
      return;
    }

    const body = rows.map((item) => {
      const selected = item.item_id === state.lotItemId;
      const unitShort = Ui.shortUnit(item.unit);
      return `
        <tr class="row-click" data-row="${item.item_id}" ${selected ? 'style="--sel:1"' : ''} title="Show lot detail">
          <td>
            <div class="cell-main">${Ui.esc(item.item_name)}</div>
            <div class="cell-sub">${Ui.esc(item.item_code)}${item.is_active ? '' : ' · Inactive'}</div>
          </td>
          <td>${Ui.esc(Ui.categoryLabel(item.category))}</td>
          <td class="fw-semibold">${Ui.qty(item.usable_stock)}${Number(item.damaged_stock) > 0 ? `<div class="cell-sub">+${Ui.qty(item.damaged_stock)} damaged</div>` : ''}</td>
          <td class="text-muted-2">${Ui.esc(unitShort)}</td>
          <td class="text-muted-2">${Ui.qty(item.minimum_stock)} ${Ui.esc(unitShort)}</td>
          <td><span class="badge-soft ${item.is_low_stock ? 'amber' : 'green'}">${item.is_low_stock ? 'Low stock' : 'Healthy'}</span></td>
          <td>${state.canWrite ? `<button class="btn-link-soft" type="button" data-edit="${item.item_id}"><i class="bi bi-pencil"></i> Edit</button>` : '<span class="text-muted-2">—</span>'}</td>
        </tr>`;
    }).join('');

    root.innerHTML = `
      <div class="table-wrap">
        <table class="table-clean">
          <thead>
            <tr><th>Material</th><th>Category</th><th>Usable stock</th><th>Unit</th><th>Minimum</th><th>Status</th><th>Action</th></tr>
          </thead>
          <tbody>${body}</tbody>
        </table>
      </div>`;
    if (countEl) countEl.textContent = `Showing ${rows.length} of ${total} pilot material records`;
  }

  async function loadLots() {
    if (!state.lotItemId) {
      state.lots = [];
      paintLot();
      return;
    }
    paintLot();
    try {
      const rows = await Api.get(`/transactions${Api.query({ item_id: state.lotItemId, transaction_type: 'RECEIPT', status: 'APPROVED', limit: 50 })}`);
      if (!state.lotItemId) return;
      state.lots = rows
        .filter((r) => r.lot_number)
        .sort((a, b) => new Date(a.transaction_date) - new Date(b.transaction_date)
          || a.transaction_id - b.transaction_id);
    } catch (_err) {
      state.lots = [];
    }
    paintLot();
  }

  function paintLot() {
    const root = document.querySelector('#inv-lot-card');
    if (!root) return;
    const item = state.items.find((i) => i.item_id === state.lotItemId);
    if (!item) {
      root.innerHTML = Ui.empty('bi-box-seam', 'No material selected', 'Select a material row to see its lot detail.');
      return;
    }
    const unitShort = Ui.shortUnit(item.unit);
    const rows = state.lots.map((lot) => `
      <tr>
        <td class="cell-main">${Ui.esc(lot.lot_number)}</td>
        <td>${Ui.esc(item.colour || '—')}</td>
        <td>${Ui.qty(lot.quantity)} ${Ui.esc(unitShort)}</td>
        <td class="text-muted-2">${Ui.esc(Ui.date(lot.transaction_date))}</td>
        <td><span class="badge-soft green">Oldest lot first</span></td>
      </tr>`).join('');

    const tableHtml = rows
      ? `<div class="table-wrap"><table class="table-clean">
           <thead><tr><th>Lot number</th><th>Colour</th><th>Received qty</th><th>Received</th><th>Picking guidance</th></tr></thead>
           <tbody>${rows}</tbody>
         </table></div>`
      : Ui.empty('bi-tags', 'No approved lots yet', 'Approved goods receipts with a lot number appear here for this material.');

    root.innerHTML = `
      <div class="section-head">
        <div>
          <h2 class="section-title">${Ui.esc(Ui.categoryLabel(item.category))} · lot detail</h2>
          <p class="section-sub">${Ui.esc(item.item_name)} · usable stock ${Ui.qty(item.usable_stock)} ${Ui.esc(unitShort)}${item.colour ? ` · colour ${Ui.esc(item.colour)}` : ''}</p>
        </div>
        <span class="badge-soft green">${Ui.esc(item.item_code)}</span>
      </div>
      ${tableHtml}`;
  }

  function openItemModal(itemId, el) {
    const editing = itemId ? state.items.find((i) => String(i.item_id) === String(itemId)) : null;
    const isEdit = Boolean(editing);
    const value = (key, fallback = '') => (editing && editing[key] !== null && editing[key] !== undefined ? editing[key] : fallback);

    const body = `
      <form id="item-form" novalidate>
        <div class="inline-alert red d-none mb-3" id="item-form-error"></div>
        <div class="row g-3">
          <div class="col-md-6">
            <label class="form-label" for="item-code">Material code (SKU)</label>
            <input class="form-control" id="item-code" maxlength="40" placeholder="e.g. FAB-002" value="${Ui.esc(value('item_code'))}" ${isEdit ? 'disabled' : ''} required>
          </div>
          <div class="col-md-6">
            <label class="form-label" for="item-name">Material name</label>
            <input class="form-control" id="item-name" maxlength="120" placeholder="e.g. Woven Fabric - Pocketing" value="${Ui.esc(value('item_name'))}" required>
          </div>
          <div class="col-md-6">
            <label class="form-label" for="item-category">Category</label>
            <select class="form-select" id="item-category">
              ${CATEGORY_OPTIONS.map(([v, l]) => `<option value="${v}" ${value('category') === v ? 'selected' : ''}>${l}</option>`).join('')}
            </select>
          </div>
          <div class="col-md-6">
            <label class="form-label" for="item-unit">Unit</label>
            <input class="form-control" id="item-unit" maxlength="20" list="unit-suggestions" placeholder="e.g. Meter, Cone, Piece" value="${Ui.esc(value('unit'))}" required>
            <datalist id="unit-suggestions">
              <option value="Meter"></option><option value="Cone"></option><option value="Piece"></option><option value="Yard"></option>
            </datalist>
          </div>
          <div class="col-md-6">
            <label class="form-label" for="item-min">Minimum stock</label>
            <input class="form-control" id="item-min" type="number" min="0" step="any" value="${Ui.esc(value('minimum_stock', 0))}" required>
          </div>
          <div class="col-md-6">
            <label class="form-label" for="item-colour">Colour (optional)</label>
            <input class="form-control" id="item-colour" maxlength="60" placeholder="e.g. Indigo Blue" value="${Ui.esc(value('colour'))}">
          </div>
          <div class="col-12">
            <label class="form-label" for="item-desc">Description (optional)</label>
            <textarea class="form-control" id="item-desc" rows="2" maxlength="500">${Ui.esc(value('description'))}</textarea>
          </div>
          ${isEdit ? `
          <div class="col-12">
            <div class="form-check">
              <input class="form-check-input" type="checkbox" id="item-active" ${editing.is_active ? 'checked' : ''}>
              <label class="form-check-label" for="item-active">Active material</label>
            </div>
          </div>` : ''}
        </div>
      </form>`;

    const footer = `
      <button type="button" class="btn btn-ghost" data-bs-dismiss="modal">Cancel</button>
      <button type="submit" form="item-form" class="btn btn-brand" id="item-save">${isEdit ? 'Save changes' : 'Add material'}</button>`;

    Ui.openModal({ title: isEdit ? 'Edit material' : 'Add material', body, footer });

    const form = document.getElementById('item-form');
    const errorBox = document.getElementById('item-form-error');
    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      errorBox.classList.add('d-none');

      const payload = {
        item_name: document.getElementById('item-name').value.trim(),
        category: document.getElementById('item-category').value,
        unit: document.getElementById('item-unit').value.trim(),
        minimum_stock: Number(document.getElementById('item-min').value),
        colour: document.getElementById('item-colour').value.trim() || null,
        description: document.getElementById('item-desc').value.trim() || null,
      };
      const code = document.getElementById('item-code').value.trim();

      const problems = [];
      if (!isEdit && code.length < 2) problems.push('Material code must be at least 2 characters.');
      if (payload.item_name.length < 2) problems.push('Material name must be at least 2 characters.');
      if (!payload.unit) problems.push('Unit is required.');
      if (!Number.isFinite(payload.minimum_stock) || payload.minimum_stock < 0) problems.push('Minimum stock must be 0 or more.');
      if (problems.length) {
        errorBox.innerHTML = `<i class="bi bi-exclamation-circle"></i><div>${problems.map(Ui.esc).join('<br>')}</div>`;
        errorBox.classList.remove('d-none');
        return;
      }

      const saveBtn = document.getElementById('item-save');
      Ui.buttonBusy(saveBtn, true, 'Saving…');
      try {
        if (isEdit) {
          payload.is_active = document.getElementById('item-active').checked;
          await Api.patch(`/items/${editing.item_id}`, payload);
          Ui.toast('Material updated.');
        } else {
          payload.item_code = code;
          await Api.post('/items', payload);
          Ui.toast('Material added.');
        }
        Ui.closeModal();
        state.items = await Api.get('/items');
        if (!state.lotItemId || !state.items.some((i) => i.item_id === state.lotItemId)) {
          const firstFabric = state.items.find((i) => i.category === 'WOVEN_FABRIC') || state.items[0];
          state.lotItemId = firstFabric ? firstFabric.item_id : null;
        }
        paintSummary();
        paintTable();
        await loadLots();
      } catch (err) {
        errorBox.innerHTML = `<i class="bi bi-exclamation-circle"></i><div>${Ui.esc(err.message)}</div>`;
        errorBox.classList.remove('d-none');
      } finally {
        Ui.buttonBusy(saveBtn, false);
      }
    });
  }

  return { render };
})();
