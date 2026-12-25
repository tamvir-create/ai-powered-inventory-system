/* Store Transactions view: submit stock movements, physical counts and history. */

const TransactionsPage = (() => {
  const TABS = [
    { key: 'RECEIPT', label: 'Receive Material', icon: 'bi-box-arrow-in-down' },
    { key: 'ISSUE', label: 'Issue Material', icon: 'bi-box-arrow-up' },
    { key: 'RETURN', label: 'Material Return', icon: 'bi-arrow-return-left' },
    { key: 'PHYSICAL_COUNT', label: 'Physical Count', icon: 'bi-clipboard-check' },
    { key: 'CORRECTION', label: 'Stock Correction', icon: 'bi-sliders' },
  ];

  const GUIDES = {
    RECEIPT: {
      text: 'The Inventory Manager must approve this receipt before usable stock changes.',
      steps: [
        ['Verify delivery', 'Match quantities against the delivery note.'],
        ['Record lot and colour', 'Fabric lot details support oldest-lot-first issuing.'],
        ['Submit for approval', 'Follow the status in transaction history.'],
      ],
    },
    ISSUE: {
      text: 'Issued material is taken from usable stock only after the Inventory Manager approves it. Pending issues reduce what you can request next.',
      steps: [
        ['Check the production request', 'Confirm the material, colour and quantity with the line supervisor.'],
        ['Enter the quantity', 'The system blocks requests above available usable stock.'],
        ['Submit for approval', 'Stock reduces only when the manager approves.'],
      ],
    },
    RETURN: {
      text: 'Returned material goes back to usable stock after the Inventory Manager approves it.',
      steps: [
        ['Check the condition', 'Choose Damaged when the material cannot go back to production.'],
        ['Add the lot if known', 'Returned fabric keeps its original lot number.'],
        ['Submit for approval', 'The manager approves or rejects the return.'],
      ],
    },
    PHYSICAL_COUNT: {
      text: 'A physical count does not change stock. It records what you counted so the manager can compare it with the system.',
      steps: [
        ['Count on the floor', 'Count usable and damaged stock separately.'],
        ['Record the count', 'The system quantity is saved together with the count.'],
        ['Manager review', 'The manager may create a stock correction for any difference.'],
      ],
    },
    CORRECTION: {
      text: 'A stock correction fixes a difference between the records and the floor. It still needs approval before stock changes.',
      steps: [
        ['Choose the direction', 'Increase when the floor has more, decrease when it has less.'],
        ['Write the reason', 'A clear note helps the manager decide correctly.'],
        ['Submit for approval', 'Stock changes only after the manager approves.'],
      ],
    },
  };

  const state = {
    items: [],
    tab: 'RECEIPT',
    historyStatus: '',
    tx: [],
    counts: [],
    canCreate: false,
    canReview: false,
    user: null,
  };

  async function render(el) {
    el.innerHTML = Ui.loading();
    state.user = Api.user();
    state.canCreate = ['INVENTORY_OFFICER', 'INVENTORY_MANAGER'].includes(state.user.role);
    state.canReview = state.user.role === 'INVENTORY_MANAGER';
    state.tab = 'RECEIPT';
    state.historyStatus = '';
    state.items = await Api.get('/items');

    el.innerHTML = `
      ${Ui.pageHeader({
        eyebrow: 'STORE OPERATIONS',
        title: 'Store Transactions',
        subtitle: 'Record and track material movements and stock checks for Main Store.',
        right: `<span class="role-chip"><i class="bi bi-lock"></i> ${Ui.esc(Ui.roleLabel(state.user.role))} view</span>`,
      })}
      ${state.canCreate ? `
      <div class="tab-bar" id="tx-tabs" role="tablist">
        ${TABS.map((t) => `
          <button class="tab-btn ${t.key === state.tab ? 'active' : ''}" type="button" role="tab"
                  aria-selected="${t.key === state.tab}" data-tab="${t.key}">
            <i class="bi ${t.icon}"></i> ${t.label}
          </button>`).join('')}
      </div>` : `
      <div class="section-card mb-3">
        <div class="inline-alert gray">
          <i class="bi bi-info-circle"></i>
          <div><strong>Admin accounts can view but cannot record stock movements.</strong><br>
          Ask an Inventory Officer or Inventory Manager to submit transactions and counts.</div>
        </div>
      </div>`}
      <div id="tx-form-section"></div>

      <div class="section-card mb-3 d-none" id="counts-card">
        <div class="section-head">
          <h2 class="section-title">Physical count history</h2>
          <span id="counts-badge"></span>
        </div>
        <div id="counts-table"></div>
      </div>

      <div class="section-card">
        <div class="section-head">
          <h2 class="section-title">Transaction history</h2>
          <select class="form-select form-select-sm" id="tx-status-filter" style="width:auto" aria-label="Filter transactions by status">
            <option value="">All statuses</option>
            <option value="PENDING">Pending</option>
            <option value="APPROVED">Approved</option>
            <option value="REJECTED">Rejected</option>
            <option value="CANCELLED">Cancelled</option>
          </select>
        </div>
        <div id="tx-history"></div>
      </div>`;

    const tabs = el.querySelector('#tx-tabs');
    if (tabs) {
      tabs.addEventListener('click', (event) => {
        const button = event.target.closest('[data-tab]');
        if (!button || button.dataset.tab === state.tab) return;
        state.tab = button.dataset.tab;
        tabs.querySelectorAll('[data-tab]').forEach((b) => {
          const active = b.dataset.tab === state.tab;
          b.classList.toggle('active', active);
          b.setAttribute('aria-selected', String(active));
        });
        paintFormSection();
        toggleCountsCard();
      });
    }

    el.querySelector('#tx-status-filter').addEventListener('change', (event) => {
      state.historyStatus = event.target.value;
      loadHistory();
    });

    paintFormSection();
    toggleCountsCard();
    await Promise.all([loadHistory(), loadCounts()]);
  }

  function toggleCountsCard() {
    const card = document.querySelector('#counts-card');
    if (card) card.classList.toggle('d-none', state.tab !== 'PHYSICAL_COUNT');
  }

  /* ---------- Form area ---------- */

  function itemOptions() {
    return state.items.map((i) => `<option value="${i.item_id}">${Ui.esc(i.item_name)} · ${Ui.esc(i.item_code)}</option>`).join('');
  }

  function materialField() {
    return `
      <div class="col-12">
        <label class="form-label" for="tx-item">Material</label>
        <select class="form-select" id="tx-item">${itemOptions()}</select>
        <div class="cell-sub mt-1" id="tx-stock-hint"></div>
      </div>`;
  }

  function qtyField(label, id, placeholder) {
    return `
      <div class="col-12 col-md-4">
        <label class="form-label" for="${id}">${label}</label>
        <input class="form-control" id="${id}" type="number" min="0" step="any" inputmode="decimal" placeholder="${placeholder}">
      </div>`;
  }

  function unitField() {
    return `
      <div class="col-12 col-md-4">
        <label class="form-label" for="tx-unit">Unit</label>
        <input class="form-control" id="tx-unit" disabled>
      </div>`;
  }

  function dateField(label) {
    return `
      <div class="col-12 col-md-4">
        <label class="form-label" for="tx-date">${label}</label>
        <input class="form-control" id="tx-date" type="date" value="${Ui.todayInput()}" disabled>
      </div>`;
  }

  function conditionField(id = 'tx-condition') {
    return `
      <div class="col-12 col-md-4">
        <label class="form-label" for="${id}">Stock condition</label>
        <select class="form-select" id="${id}">
          <option value="USABLE">Usable</option>
          <option value="DAMAGED">Damaged</option>
        </select>
      </div>`;
  }

  function buildFormHtml() {
    const tab = state.tab;

    if (tab === 'RECEIPT') {
      return formShell(`
        <div class="row g-3">
          ${materialField()}
          <div class="col-12 col-md-8">
            <label class="form-label" for="tx-note">Supplier reference</label>
            <input class="form-control" id="tx-note" maxlength="160" placeholder="Enter delivery reference">
          </div>
        </div>
        <div class="row g-3 mt-0">
          ${qtyField('Received quantity', 'tx-qty', 'Enter quantity')}
          ${unitField()}
          ${dateField('Receipt date')}
        </div>
        <div class="row g-3 mt-0">
          <div class="col-12 col-md-8">
            <label class="form-label" for="tx-lot">Lot number</label>
            <input class="form-control" id="tx-lot" maxlength="80" placeholder="Enter fabric lot">
          </div>
        </div>`, 'Submit for approval');
    }

    if (tab === 'ISSUE') {
      return formShell(`
        <div class="row g-3">
          ${materialField()}
          <div class="col-12 col-md-8">
            <label class="form-label" for="tx-note">Production reference</label>
            <input class="form-control" id="tx-note" maxlength="160" placeholder="Batch, line or work order">
          </div>
        </div>
        <div class="row g-3 mt-0">
          ${qtyField('Issue quantity', 'tx-qty', 'Enter quantity')}
          ${unitField()}
          ${dateField('Issue date')}
        </div>`, 'Submit for approval');
    }

    if (tab === 'RETURN') {
      return formShell(`
        <div class="row g-3">
          ${materialField()}
          <div class="col-12 col-md-8">
            <label class="form-label" for="tx-note">Return reference</label>
            <input class="form-control" id="tx-note" maxlength="160" placeholder="Return note or reason">
          </div>
        </div>
        <div class="row g-3 mt-0">
          ${qtyField('Returned quantity', 'tx-qty', 'Enter quantity')}
          ${unitField()}
          ${dateField('Return date')}
        </div>
        <div class="row g-3 mt-0">
          <div class="col-12 col-md-8">
            <label class="form-label" for="tx-lot">Lot number</label>
            <input class="form-control" id="tx-lot" maxlength="80" placeholder="Original lot number (optional)">
          </div>
          ${conditionField()}
        </div>`, 'Submit for approval');
    }

    if (tab === 'CORRECTION') {
      return formShell(`
        <div class="row g-3">
          ${materialField()}
          <div class="col-12 col-md-8">
            <label class="form-label" for="tx-direction">Correction direction</label>
            <select class="form-select" id="tx-direction">
              <option value="ADJUSTMENT_OUT">Decrease — floor stock is lower than the system</option>
              <option value="ADJUSTMENT_IN">Increase — floor stock is higher than the system</option>
            </select>
          </div>
        </div>
        <div class="row g-3 mt-0">
          ${qtyField('Correction quantity', 'tx-qty', 'Enter quantity')}
          ${unitField()}
          ${dateField('Correction date')}
        </div>
        <div class="row g-3 mt-0">
          <div class="col-12 col-md-8">
            <label class="form-label" for="tx-note">Reason for correction</label>
            <input class="form-control" id="tx-note" maxlength="160" placeholder="Describe the reason">
          </div>
          ${conditionField()}
        </div>`, 'Submit for approval');
    }

    // Physical count
    return formShell(`
      <div class="row g-3">
        ${materialField()}
      </div>
      <div class="row g-3 mt-0">
        ${qtyField('Counted quantity', 'tx-qty', 'Enter counted quantity')}
        ${unitField()}
        ${dateField('Count date')}
      </div>
      <div class="row g-3 mt-0">
        ${conditionField('tx-condition')}
        <div class="col-12 col-md-8">
          <label class="form-label" for="tx-note">Notes</label>
          <input class="form-control" id="tx-note" maxlength="500" placeholder="Area counted, helper name, remarks">
        </div>
      </div>`, 'Record count');
  }

  function formShell(inner, submitLabel) {
    return `
      <form id="tx-form" novalidate>
        <div class="inline-alert red d-none mb-3" id="tx-form-error" role="alert"></div>
        ${inner}
        <div class="form-actions">
          <button type="button" class="btn btn-ghost" id="tx-clear">Clear form</button>
          <button type="submit" class="btn btn-brand" id="tx-submit">${Ui.esc(submitLabel)} <i class="bi bi-arrow-right"></i></button>
        </div>
      </form>`;
  }

  function paintFormSection() {
    const root = document.querySelector('#tx-form-section');
    if (!root) return;

    if (!state.canCreate) {
      root.innerHTML = '';
      return;
    }
    if (!state.items.length) {
      root.innerHTML = `
        <div class="section-card mb-3">
          ${Ui.empty('bi-box-seam', 'No active materials', 'Add materials on the Inventory page before recording stock movements.')}
        </div>`;
      return;
    }

    const guide = GUIDES[state.tab];
    const cardTitle = {
      RECEIPT: 'New goods receipt',
      ISSUE: 'New material issue',
      RETURN: 'New material return',
      PHYSICAL_COUNT: 'New physical count',
      CORRECTION: 'New stock correction',
    }[state.tab];
    const cardSub = {
      RECEIPT: 'Enter the actual quantity received and its supplier reference.',
      ISSUE: 'Enter the quantity sent to production.',
      RETURN: 'Record material coming back from production.',
      PHYSICAL_COUNT: 'Enter what you actually counted on the floor.',
      CORRECTION: 'Request a correction to the recorded stock.',
    }[state.tab];

    root.innerHTML = `
      <div class="row g-3 mb-3">
        <div class="col-lg-8">
          <div class="section-card h-100">
            <div class="section-head">
              <div>
                <h2 class="section-title">${cardTitle}</h2>
                <p class="section-sub">${cardSub}</p>
              </div>
            </div>
            ${buildFormHtml()}
          </div>
        </div>
        <div class="col-lg-4">
          <div class="section-card guidance h-100">
            <div class="guidance-head">
              <span class="icon-chip"><i class="bi bi-shield-lock"></i></span>
              <div>
                <h4>Before stock is posted</h4>
                <p>${Ui.esc(guide.text)}</p>
              </div>
            </div>
            ${guide.steps.map(([title, text], index) => `
              <div class="guide-step">
                <span class="guide-num">0${index + 1}</span>
                <div>
                  <div class="guide-title">${Ui.esc(title)}</div>
                  <div class="guide-text">${Ui.esc(text)}</div>
                </div>
              </div>`).join('')}
          </div>
        </div>
      </div>`;

    const form = root.querySelector('#tx-form');
    const itemSelect = root.querySelector('#tx-item');

    const updateItemInfo = () => {
      const item = state.items.find((i) => String(i.item_id) === itemSelect.value);
      root.querySelector('#tx-unit').value = item ? item.unit : '';
      const hint = root.querySelector('#tx-stock-hint');
      hint.textContent = item
        ? `Usable stock: ${Ui.qty(item.usable_stock)} ${Ui.shortUnit(item.unit)} · Minimum: ${Ui.qty(item.minimum_stock)} ${Ui.shortUnit(item.unit)}`
        : '';
    };
    itemSelect.addEventListener('change', updateItemInfo);
    updateItemInfo();

    root.querySelector('#tx-clear').addEventListener('click', () => {
      paintFormSection();
      const first = document.querySelector('#tx-item');
      if (first) first.focus();
    });

    form.addEventListener('submit', (event) => {
      event.preventDefault();
      submitForm();
    });
  }

  function showFormError(message) {
    const box = document.querySelector('#tx-form-error');
    if (!box) return;
    box.innerHTML = `<i class="bi bi-exclamation-circle"></i><div>${Ui.esc(message)}</div>`;
    box.classList.remove('d-none');
    box.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }

  async function submitForm() {
    const tab = state.tab;
    const itemId = Number(document.querySelector('#tx-item').value);
    const qtyInput = document.querySelector('#tx-qty');
    const rawQty = qtyInput.value.trim();
    const quantity = Number(rawQty);
    const item = state.items.find((i) => i.item_id === itemId);
    const note = (document.querySelector('#tx-note')?.value || '').trim();
    const lot = (document.querySelector('#tx-lot')?.value || '').trim();
    const condition = document.querySelector('#tx-condition')?.value || 'USABLE';

    const problems = [];
    if (!item) problems.push('Select a material.');
    if (tab === 'PHYSICAL_COUNT') {
      if (rawQty === '' || !Number.isFinite(quantity) || quantity < 0) problems.push('Enter the counted quantity (0 or more).');
    } else if (rawQty === '' || !Number.isFinite(quantity) || quantity <= 0) {
      problems.push('Enter a quantity greater than 0.');
    }
    if (problems.length) {
      showFormError(problems.join(' '));
      qtyInput.focus();
      return;
    }

    const submitBtn = document.querySelector('#tx-submit');
    Ui.buttonBusy(submitBtn, true, 'Submitting…');
    const errorBox = document.querySelector('#tx-form-error');
    errorBox.classList.add('d-none');

    try {
      if (tab === 'PHYSICAL_COUNT') {
        await Api.post('/transactions/physical-counts', {
          item_id: itemId,
          counted_quantity: quantity,
          counted_condition: condition,
          notes: note || null,
        });
        Ui.toast('Physical count recorded. The Inventory Manager will review it.');
        paintFormSection();
        await loadCounts();
      } else {
        let transactionType = tab;
        if (tab === 'CORRECTION') transactionType = document.querySelector('#tx-direction').value;
        const payload = {
          item_id: itemId,
          transaction_type: transactionType,
          stock_condition: tab === 'RECEIPT' || tab === 'ISSUE' ? 'USABLE' : condition,
          quantity,
          reference_note: note || null,
        };
        if (tab === 'RECEIPT' || tab === 'RETURN') payload.lot_number = lot || null;
        const created = await Api.post('/transactions', payload);
        Ui.toast(`${created.transaction_ref} submitted for approval by the Inventory Manager.`);
        paintFormSection();
        await Promise.all([loadHistory(), loadCounts()]);
      }
    } catch (err) {
      showFormError(err.message);
    } finally {
      const button = document.querySelector('#tx-submit');
      if (button) Ui.buttonBusy(button, false);
      else Ui.buttonBusy(submitBtn, false);
    }
  }

  /* ---------- Transaction history ---------- */

  async function loadHistory() {
    const root = document.querySelector('#tx-history');
    if (!root) return;
    root.innerHTML = Ui.loading('Loading history…');
    try {
      state.tx = await Api.get(`/transactions${Api.query({ status: state.historyStatus, limit: 100 })}`);
      paintHistory();
    } catch (err) {
      root.innerHTML = Ui.errorBlock(err.message);
    }
  }

  function paintHistory() {
    const root = document.querySelector('#tx-history');
    if (!root) return;
    if (!state.tx.length) {
      root.innerHTML = state.historyStatus
        ? Ui.empty('bi-funnel', 'No transactions with this status', 'Choose another status to see more.')
        : Ui.empty('bi-arrow-left-right', 'No transactions yet', 'Submitted transactions appear here and wait for approval.');
      return;
    }
    const rows = state.tx.map((t) => {
      const positive = ['OPENING', 'RECEIPT', 'RETURN', 'ADJUSTMENT_IN'].includes(t.transaction_type);
      return `
        <tr class="row-click" data-tx="${t.transaction_id}" title="Open transaction detail">
          <td class="cell-main">${Ui.esc(t.transaction_ref)}</td>
          <td>${Ui.esc(t.item_name || '—')}</td>
          <td class="text-muted-2">${Ui.esc(Ui.typeLabel(t.transaction_type))}${t.transaction_type === 'ADJUSTMENT_IN' ? ' (increase)' : ''}${t.transaction_type === 'ADJUSTMENT_OUT' ? ' (decrease)' : ''}</td>
          <td class="${positive ? 'qty-in' : 'qty-out'}">${Ui.signed(t.transaction_type, t.quantity, Ui.shortUnit(t.unit))}</td>
          <td class="text-muted-2">${Ui.esc(Ui.date(t.transaction_date))}</td>
          <td>${Ui.txStatusBadge(t.status)}</td>
        </tr>`;
    }).join('');

    root.innerHTML = `
      <div class="table-wrap">
        <table class="table-clean">
          <thead><tr><th>Reference</th><th>Material</th><th>Transaction type</th><th>Quantity</th><th>Date</th><th>Status</th></tr></thead>
          <tbody>${rows}</tbody>
        </table>
      </div>`;
    root.querySelector('tbody').addEventListener('click', (event) => {
      const row = event.target.closest('[data-tx]');
      if (!row) return;
      const tx = state.tx.find((t) => String(t.transaction_id) === row.dataset.tx);
      if (tx) openTxDetail(tx);
    });
  }

  function openTxDetail(tx) {
    const canCancel = tx.status === 'PENDING'
      && (state.canReview || tx.created_by === state.user.user_id);
    const positive = ['OPENING', 'RECEIPT', 'RETURN', 'ADJUSTMENT_IN'].includes(tx.transaction_type);

    const rows = [
      ['Reference', Ui.esc(tx.transaction_ref)],
      ['Material', `${Ui.esc(tx.item_name || '—')} · ${Ui.esc(tx.item_code || '')}`],
      ['Type', Ui.esc(Ui.typeLabel(tx.transaction_type))],
      ['Quantity', `<span class="${positive ? 'qty-in' : 'qty-out'}">${Ui.signed(tx.transaction_type, tx.quantity, tx.unit)}</span>`],
      ['Condition', Ui.esc(tx.stock_condition)],
      ['Lot number', tx.lot_number ? Ui.esc(tx.lot_number) : '—'],
      ['Note', tx.reference_note ? Ui.esc(tx.reference_note) : '—'],
      ['Date', Ui.esc(Ui.dateTime(tx.transaction_date))],
      ['Status', Ui.txStatusBadge(tx.status)],
      ['Submitted by', Ui.esc(tx.created_by_name || '—')],
    ];
    if (tx.decision) {
      rows.push(['Decision', Ui.decisionBadge(tx.decision)]);
      rows.push(['Decided by', Ui.esc(tx.decided_by_name || '—')]);
      rows.push(['Decided at', Ui.esc(Ui.dateTime(tx.decided_at))]);
      rows.push(['Decision note', tx.decision_note ? Ui.esc(tx.decision_note) : '—']);
    }

    const footer = `
      <button type="button" class="btn btn-ghost" data-bs-dismiss="modal">Close</button>
      ${canCancel ? `<button type="button" class="btn btn-ghost text-danger" id="tx-cancel-btn" data-confirm="0">Cancel request</button>` : ''}`;

    Ui.openModal({
      title: `Transaction ${tx.transaction_ref}`,
      body: `<dl class="detail-grid">${rows.map(([k, v]) => `<dt>${k}</dt><dd>${v}</dd>`).join('')}</dl>`,
      footer,
    });

    const cancelBtn = document.getElementById('tx-cancel-btn');
    if (cancelBtn) {
      cancelBtn.addEventListener('click', async () => {
        if (cancelBtn.dataset.confirm !== '1') {
          cancelBtn.dataset.confirm = '1';
          cancelBtn.textContent = 'Click again to confirm';
          return;
        }
        Ui.buttonBusy(cancelBtn, true, 'Cancelling…');
        try {
          await Api.post(`/transactions/${tx.transaction_id}/cancel`);
          Ui.closeModal();
          Ui.toast(`${tx.transaction_ref} cancelled.`);
          await Promise.all([loadHistory(), loadCounts()]);
        } catch (err) {
          Ui.toast(err.message, 'error');
          Ui.buttonBusy(cancelBtn, false);
          cancelBtn.dataset.confirm = '0';
          cancelBtn.textContent = 'Cancel request';
        }
      });
    }
  }

  /* ---------- Physical counts ---------- */

  async function loadCounts() {
    try {
      state.counts = await Api.get(`/transactions/physical-counts${Api.query({ limit: 50 })}`);
      paintCounts();
    } catch (err) {
      const root = document.querySelector('#counts-table');
      if (root) root.innerHTML = Ui.errorBlock(err.message);
    }
  }

  function paintCounts() {
    const root = document.querySelector('#counts-table');
    const badge = document.querySelector('#counts-badge');
    if (!root) return;
    const pending = state.counts.filter((c) => c.review_status === 'PENDING').length;
    if (badge) badge.innerHTML = pending ? `<span class="badge-soft amber">${pending} pending review</span>` : '';

    if (!state.counts.length) {
      root.innerHTML = Ui.empty('bi-clipboard-check', 'No physical counts yet', 'Recorded counts appear here for manager review.');
      return;
    }

    const rows = state.counts.map((c) => {
      const diff = Number(c.difference || 0);
      const diffText = Math.abs(diff) < 1e-9
        ? '<span class="text-muted-2">0</span>'
        : `<span class="fw-semibold" style="color:var(--amber)">${diff > 0 ? '+' : '−'}${Ui.qty(Math.abs(diff))} ${Ui.esc(Ui.shortUnit(c.unit))}</span>`;
      const canReview = state.canReview && c.review_status === 'PENDING';
      return `
        <tr class="row-click" data-count="${c.count_id}" title="Open count detail">
          <td>
            <div class="cell-main">${Ui.esc(c.item_name || '—')}</div>
            <div class="cell-sub">${Ui.esc(c.counted_condition)}</div>
          </td>
          <td>${Ui.qty(c.counted_quantity)} ${Ui.esc(Ui.shortUnit(c.unit))}</td>
          <td>${Ui.qty(c.system_quantity)} ${Ui.esc(Ui.shortUnit(c.unit))}</td>
          <td>${diffText}</td>
          <td class="text-muted-2">${Ui.esc(Ui.date(c.count_date))}</td>
          <td class="text-muted-2">${Ui.esc(c.counted_by_name || '—')}</td>
          <td>${Ui.countStatusBadge(c.review_status)}</td>
          <td>${canReview ? `<button class="btn btn-brand btn-sm" type="button" data-review="${c.count_id}">Review</button>` : ''}</td>
        </tr>`;
    }).join('');

    root.innerHTML = `
      <div class="table-wrap">
        <table class="table-clean">
          <thead><tr><th>Material</th><th>Counted</th><th>System</th><th>Difference</th><th>Date</th><th>Counted by</th><th>Status</th><th></th></tr></thead>
          <tbody>${rows}</tbody>
        </table>
      </div>`;

    root.querySelector('tbody').addEventListener('click', (event) => {
      const reviewBtn = event.target.closest('[data-review]');
      if (reviewBtn) {
        event.stopPropagation();
        const count = state.counts.find((c) => String(c.count_id) === reviewBtn.dataset.review);
        if (count) openCountReview(count);
        return;
      }
      const row = event.target.closest('[data-count]');
      if (row) {
        const count = state.counts.find((c) => String(c.count_id) === row.dataset.count);
        if (count) openCountDetail(count);
      }
    });
  }

  function countSummaryRows(c) {
    const diff = Number(c.difference || 0);
    const diffText = Math.abs(diff) < 1e-9
      ? '0'
      : `${diff > 0 ? '+' : '−'}${Ui.qty(Math.abs(diff))} ${Ui.esc(Ui.shortUnit(c.unit))}`;
    return [
      ['Material', `${Ui.esc(c.item_name || '—')} · ${Ui.esc(c.item_code || '')}`],
      ['Counted quantity', `${Ui.qty(c.counted_quantity)} ${Ui.esc(Ui.shortUnit(c.unit))}`],
      ['System quantity', `${Ui.qty(c.system_quantity)} ${Ui.esc(Ui.shortUnit(c.unit))}`],
      ['Difference', diffText],
      ['Condition', Ui.esc(c.counted_condition)],
      ['Counted by', Ui.esc(c.counted_by_name || '—')],
      ['Count date', Ui.esc(Ui.dateTime(c.count_date))],
      ['Notes', c.notes ? Ui.esc(c.notes) : '—'],
      ['Review', Ui.countStatusBadge(c.review_status)],
    ];
  }

  function openCountDetail(c) {
    Ui.openModal({
      title: `Physical count #${c.count_id}`,
      body: `<dl class="detail-grid">${countSummaryRows(c).map(([k, v]) => `<dt>${k}</dt><dd>${v}</dd>`).join('')}</dl>`,
      footer: `
        ${state.canReview && c.review_status === 'PENDING' ? `<button type="button" class="btn btn-brand" id="count-review-open">Review count</button>` : ''}
        <button type="button" class="btn btn-ghost" data-bs-dismiss="modal">Close</button>`,
    });
    const reviewOpen = document.getElementById('count-review-open');
    if (reviewOpen) reviewOpen.addEventListener('click', () => openCountReview(c));
  }

  function openCountReview(c) {
    const diff = Number(c.difference || 0);
    const hasDiff = Math.abs(diff) > 1e-9;
    const unitShort = Ui.shortUnit(c.unit);
    const adjustLabel = hasDiff
      ? `Create a stock correction for the difference (${diff > 0 ? '+' : '−'}${Ui.qty(Math.abs(diff))} ${unitShort})`
      : 'Create a stock correction for the difference';

    const body = `
      <dl class="detail-grid mb-3">${countSummaryRows(c).map(([k, v]) => `<dt>${k}</dt><dd>${v}</dd>`).join('')}</dl>
      <div class="inline-alert red d-none mb-3" id="cr-error" role="alert"></div>
      <form id="cr-form" novalidate>
        <label class="form-label" for="cr-status">Review decision</label>
        <select class="form-select mb-3" id="cr-status">
          <option value="REVIEWED">Reviewed — count is correct</option>
          <option value="REJECTED">Rejected — count is not accepted</option>
        </select>
        <label class="form-label" for="cr-notes">Review note (optional)</label>
        <textarea class="form-control mb-3" id="cr-notes" rows="2" maxlength="500" placeholder="Add a note for the record"></textarea>
        <div class="form-check">
          <input class="form-check-input" type="checkbox" id="cr-adjust" ${hasDiff ? '' : 'disabled'}>
          <label class="form-check-label" for="cr-adjust">${Ui.esc(adjustLabel)}</label>
        </div>
        <div class="cell-sub mt-1">The correction starts as PENDING and still needs approval before stock changes.</div>
      </form>`;

    const footer = `
      <button type="button" class="btn btn-ghost" data-bs-dismiss="modal">Cancel</button>
      <button type="submit" form="cr-form" class="btn btn-brand" id="cr-save">Save review</button>`;

    Ui.openModal({ title: `Review count #${c.count_id}`, body, footer });

    const statusSelect = document.getElementById('cr-status');
    const adjustCheck = document.getElementById('cr-adjust');
    statusSelect.addEventListener('change', () => {
      if (statusSelect.value !== 'REVIEWED') adjustCheck.checked = false;
      adjustCheck.disabled = !hasDiff || statusSelect.value !== 'REVIEWED';
    });

    document.getElementById('cr-form').addEventListener('submit', async (event) => {
      event.preventDefault();
      const errorBox = document.getElementById('cr-error');
      errorBox.classList.add('d-none');
      const saveBtn = document.getElementById('cr-save');
      const createAdjustment = adjustCheck.checked && statusSelect.value === 'REVIEWED' && hasDiff;
      Ui.buttonBusy(saveBtn, true, 'Saving…');
      try {
        const result = await Api.post(`/approvals/counts/${c.count_id}/review`, {
          review_status: statusSelect.value,
          notes: document.getElementById('cr-notes').value.trim() || null,
          create_adjustment: createAdjustment,
        });
        Ui.closeModal();
        if (result.adjustment_transaction_id && createAdjustment) {
          Ui.toast('Count reviewed. A stock correction was created and is waiting for approval.');
        } else {
          Ui.toast(`Count ${result.review_status.toLowerCase()}.`);
        }
        await Promise.all([loadCounts(), loadHistory()]);
      } catch (err) {
        errorBox.innerHTML = `<i class="bi bi-exclamation-circle"></i><div>${Ui.esc(err.message)}</div>`;
        errorBox.classList.remove('d-none');
        Ui.buttonBusy(saveBtn, false);
      }
    });
  }

  return { render };
})();
