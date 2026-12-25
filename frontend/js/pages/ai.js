/* AI & Approval Center: agent findings, pending approvals, knowledge base, decision history. */

const AiPage = (() => {
  const state = { agents: null, calls: {}, items: [] };

  const ok = (result) => (result && result.status === 'fulfilled' ? result.value : null);

  const APPROVE_LABELS = {
    OPENING: 'Approve opening stock',
    RECEIPT: 'Approve receipt',
    ISSUE: 'Approve issue',
    RETURN: 'Approve return',
    ADJUSTMENT_IN: 'Approve correction',
    ADJUSTMENT_OUT: 'Approve correction',
  };

  const POSITIVE_TYPES = ['OPENING', 'RECEIPT', 'RETURN', 'ADJUSTMENT_IN'];

  async function render(el) {
    el.innerHTML = Ui.loading();
    const user = Api.user();
    const canViewApprovals = ['ADMIN', 'INVENTORY_MANAGER'].includes(user.role);
    const canDecide = user.role === 'INVENTORY_MANAGER';

    const [mon, fore, aud, intel, itemsR, pendingR, historyR, questionsR] = await Promise.allSettled([
      Api.get('/agents/monitoring'),
      Api.get('/agents/forecast'),
      Api.get('/agents/audit'),
      Api.get('/agents/intelligence'),
      Api.get('/items'),
      canViewApprovals ? Api.get('/approvals/pending') : Promise.resolve(null),
      canViewApprovals ? Api.get('/approvals/history?limit=50') : Promise.resolve(null),
      Api.get('/knowledge/questions'),
    ]);

    const calls = { monitoring: ok(mon), forecast: ok(fore), audit: ok(aud), intelligence: ok(intel) };
    state.calls = calls;
    state.items = ok(itemsR) || [];
    const pending = ok(pendingR) || [];
    const history = ok(historyR) || [];
    const questions = (ok(questionsR) || []).filter((q) => q.is_active);

    const cards = buildAgentCards(calls);

    el.innerHTML = `
      ${Ui.pageHeader({
        eyebrow: 'DECISION SUPPORT',
        title: 'AI & Approval Center',
        subtitle: 'Review agent findings, check approved guidance, and decide pending requests.',
        right: canDecide
          ? '<span class="role-chip"><i class="bi bi-lock"></i> Manager approval only</span>'
          : '<span class="role-chip"><i class="bi bi-stars"></i> Advisory view</span>',
      })}

      <h2 class="section-title mb-2">Agent findings</h2>
      <div class="row g-3 mb-3">
        ${cards.map((c) => `
          <div class="col-12 col-sm-6 col-xl-3">
            <button class="agent-card" type="button" data-agent="${c.key}">
              <div class="d-flex justify-content-between align-items-start gap-2">
                <span class="icon-chip"><i class="bi ${c.icon}"></i></span>
                <span class="badge-soft ${c.badge.cls}">${Ui.esc(c.badge.text)}</span>
              </div>
              <h4>${Ui.esc(c.title)}</h4>
              <p class="agent-text">${Ui.esc(c.text)}</p>
              <span class="agent-more">Open details <i class="bi bi-arrow-right"></i></span>
            </button>
          </div>`).join('')}
      </div>

      <div class="row g-3 mb-3">
        <div class="col-lg-6">
          <div class="section-card h-100" id="pending-card">
            <div class="section-head">
              <h2 class="section-title">Pending approvals</h2>
              ${canViewApprovals ? `<span class="badge-soft ${pending.length ? 'amber' : 'green'}">${pending.length} pending</span>` : ''}
            </div>
            <div id="pending-list"></div>
          </div>
        </div>
        <div class="col-lg-6">
          <div class="section-card h-100" id="kb-card">
            <div class="section-head">
              <h2 class="section-title">Inventory Knowledge Base</h2>
              <span class="badge-soft green">Approved sources</span>
            </div>
            <div class="d-flex gap-2 flex-wrap">
              <select class="form-select" id="kb-question" style="flex:1 1 220px" aria-label="Choose a question">
                ${questions.map((q) => `<option value="${q.question_id}">${Ui.esc(q.question_text)}</option>`).join('')}
                <option value="__custom__">Type my own question…</option>
              </select>
              <button class="btn btn-brand" id="kb-ask" type="button">Ask AI <i class="bi bi-arrow-right"></i></button>
            </div>
            <input class="form-control mt-2 d-none" id="kb-custom" maxlength="500" placeholder="Type your question and press Ask AI">
            <div id="kb-result"></div>
            <p class="cell-sub mt-3 mb-0">AI findings are advisory. Only the Inventory Manager can approve stock changes.</p>
          </div>
        </div>
      </div>

      ${canViewApprovals ? `
      <div class="section-card">
        <div class="section-head">
          <h2 class="section-title">Decision history</h2>
          <span class="cell-sub">${history.length} decision${history.length === 1 ? '' : 's'}</span>
        </div>
        ${decisionHistoryTable(history)}
      </div>` : ''}`;

    /* Agent cards: open detail modal */
    el.querySelectorAll('[data-agent]').forEach((button) => {
      button.addEventListener('click', () => openAgentDetail(button.dataset.agent));
    });

    /* Pending approvals */
    const pendingRoot = el.querySelector('#pending-list');
    pendingRoot.innerHTML = pendingListHtml(pending, canDecide, canViewApprovals);
    pendingRoot.addEventListener('click', (event) => handleDecisionClick(event, pendingRoot, el));

    /* Knowledge base */
    const select = el.querySelector('#kb-question');
    const custom = el.querySelector('#kb-custom');
    const askBtn = el.querySelector('#kb-ask');
    const resultRoot = el.querySelector('#kb-result');

    const syncCustom = () => {
      const isCustom = select.value === '__custom__';
      custom.classList.toggle('d-none', !isCustom);
      if (isCustom) {
        askBtn.innerHTML = 'Ask AI <i class="bi bi-arrow-right"></i>';
        custom.focus();
      } else {
        // Enter in the custom field should not submit when hidden.
        custom.value = '';
      }
    };
    if (!questions.length) {
      select.value = '__custom__';
    }
    syncCustom();
    select.addEventListener('change', syncCustom);
    custom.addEventListener('keydown', (event) => {
      if (event.key === 'Enter') {
        event.preventDefault();
        ask();
      }
    });
    askBtn.addEventListener('click', ask);

    async function ask() {
      const question = select.value === '__custom__'
        ? custom.value.trim()
        : select.options[select.selectedIndex].text;
      if (!question) {
        Ui.toast('Type your question first.', 'warning');
        custom.focus();
        return;
      }
      Ui.buttonBusy(askBtn, true, 'Thinking…');
      try {
        const res = await Api.post('/knowledge/ask', { question });
        const source = (res.answers && res.answers[0] && res.answers[0].source_title)
          || (res.chunks && res.chunks[0] && res.chunks[0].source_title)
          || null;
        resultRoot.innerHTML = `
          <div class="ai-answer">
            <div class="ai-answer-head">
              <i class="bi bi-stars"></i> AI ANSWER
              ${res.reliable ? '' : '<span class="badge-soft amber ms-2">Low confidence</span>'}
            </div>
            <p>${Ui.esc(res.answer || '')}</p>
            ${source ? `<div class="answer-source">Source: ${Ui.esc(source)}</div>` : ''}
          </div>
          ${res.note ? `<p class="cell-sub mt-2 mb-0">${Ui.esc(res.note)}</p>` : ''}`;
      } catch (err) {
        resultRoot.innerHTML = `<div class="inline-alert red mt-3"><i class="bi bi-exclamation-circle"></i><div>${Ui.esc(err.message)}</div></div>`;
      } finally {
        Ui.buttonBusy(askBtn, false);
      }
    }
  }

  /* ---------- Agent cards ---------- */

  function buildAgentCards(calls) {
    const unavailable = { badge: { cls: 'gray', text: 'Unavailable' }, text: 'This agent could not run. Try again in a moment.' };
    const mon = calls.monitoring;
    const fore = calls.forecast;
    const aud = calls.audit;
    const intel = calls.intelligence;

    const cards = [];

    if (mon) {
      const n = mon.alert_count || 0;
      cards.push({
        key: 'monitoring', icon: 'bi-exclamation-triangle', title: 'Inventory Monitoring',
        badge: n ? { cls: 'amber', text: `${n} low-stock alert${n === 1 ? '' : 's'}` } : { cls: 'green', text: 'All healthy' },
        text: (mon.alerts && mon.alerts[0] && mon.alerts[0].message) || mon.summary,
      });
    } else cards.push({ key: 'monitoring', icon: 'bi-exclamation-triangle', title: 'Inventory Monitoring', ...unavailable });

    if (fore) {
      const forecasts = fore.forecasts || [];
      const shortages = forecasts.filter((f) => f.possible_shortage).length;
      const limited = forecasts.filter((f) => f.insufficient_history).length;
      let badge = { cls: 'green', text: 'No shortage seen' };
      if (shortages > 0) badge = { cls: 'amber', text: `${shortages} possible shortage${shortages === 1 ? '' : 's'}` };
      else if (forecasts.length && limited === forecasts.length) badge = { cls: 'amber', text: 'Limited history' };
      const firstShortage = forecasts.find((f) => f.possible_shortage);
      cards.push({
        key: 'forecast', icon: 'bi-graph-up-arrow', title: 'Stock Forecasting',
        badge, text: (firstShortage && firstShortage.message) || fore.summary,
      });
    } else cards.push({ key: 'forecast', icon: 'bi-graph-up-arrow', title: 'Stock Forecasting', ...unavailable });

    if (aud) {
      const n = (aud.discrepancies || []).length;
      const pendingCount = (aud.pending_approvals || []).length;
      let badge = { cls: 'green', text: 'No discrepancy' };
      if (n > 0) badge = { cls: 'amber', text: `${n} stock discrepanc${n === 1 ? 'y' : 'ies'}` };
      else if (pendingCount > 0) badge = { cls: 'amber', text: `${pendingCount} pending` };
      cards.push({
        key: 'audit', icon: 'bi-clipboard-check', title: 'Store Operations & Audit',
        badge,
        text: (aud.discrepancies && aud.discrepancies[0] && aud.discrepancies[0].message) || 'No stock discrepancies were found in recent physical counts.',
      });
    } else cards.push({ key: 'audit', icon: 'bi-clipboard-check', title: 'Store Operations & Audit', ...unavailable });

    if (intel) {
      const fast = intel.fast_moving || [];
      const badge = fast.length
        ? { cls: 'green', text: `${fast.length} fast-moving` }
        : { cls: 'gray', text: 'No usage data' };
      cards.push({
        key: 'intelligence', icon: 'bi-bar-chart-line', title: 'Inventory Intelligence',
        badge, text: intel.summary,
      });
    } else cards.push({ key: 'intelligence', icon: 'bi-bar-chart-line', title: 'Inventory Intelligence', ...unavailable });

    return cards;
  }

  function openAgentDetail(key) {
    const data = state.calls[key];
    if (!data) {
      Ui.toast('This agent is not available right now.', 'warning');
      return;
    }
    const builders = {
      monitoring: monitoringDetail,
      forecast: forecastDetail,
      audit: auditDetail,
      intelligence: intelligenceDetail,
    };
    Ui.openModal({
      title: data.agent || 'Agent findings',
      size: 'modal-lg',
      body: builders[key](data),
      footer: '<button type="button" class="btn btn-ghost" data-bs-dismiss="modal">Close</button>',
    });
  }

  function miniTable(headers, rows) {
    return `
      <div class="table-wrap">
        <table class="table-clean">
          <thead><tr>${headers.map((h) => `<th>${Ui.esc(h)}</th>`).join('')}</tr></thead>
          <tbody>${rows.join('')}</tbody>
        </table>
      </div>`;
  }

  function monitoringDetail(d) {
    const alerts = d.alerts || [];
    const body = alerts.length
      ? miniTable(
        ['Material', 'Usable', 'Minimum', 'Alert', 'Message'],
        alerts.map((a) => `
          <tr>
            <td class="cell-main">${Ui.esc(a.item_name)}</td>
            <td>${Ui.qty(a.usable_stock)} ${Ui.esc(a.unit)}</td>
            <td>${Ui.qty(a.minimum_stock)} ${Ui.esc(a.unit)}</td>
            <td><span class="badge-soft ${a.severity === 'info' ? 'gray' : 'amber'}">${Ui.esc(String(a.alert_type).replace(/_/g, ' '))}</span></td>
            <td class="text-muted-2">${Ui.esc(a.message)}</td>
          </tr>`),
      )
      : Ui.empty('bi-check2-circle', 'No alerts', 'All active materials are at or above their minimum stock level.');

    return `
      <p>${Ui.esc(d.summary)}</p>
      ${body}
      ${d.note ? `<p class="cell-sub mt-3 mb-0">${Ui.esc(d.note)}</p>` : ''}`;
  }

  function forecastDetail(d) {
    const rows = (d.forecasts || []).map((f) => {
      let status = '<span class="badge-soft green">Covered</span>';
      if (f.insufficient_history) status = '<span class="badge-soft gray">Limited history</span>';
      else if (f.possible_shortage) status = '<span class="badge-soft amber">Shortage risk</span>';
      return `
        <tr>
          <td class="cell-main">${Ui.esc(f.item_name)}</td>
          <td>${Ui.qty(f.usable_stock)} ${Ui.esc(Ui.shortUnit(f.unit))}</td>
          <td>${f.average_daily_usage === null ? '—' : `${Ui.qty(f.average_daily_usage)} ${Ui.esc(Ui.shortUnit(f.unit))}`}</td>
          <td>${f.estimated_need === null ? '—' : `${Ui.qty(f.estimated_need)} ${Ui.esc(Ui.shortUnit(f.unit))}`}</td>
          <td>${f.estimated_days_remaining === null || f.estimated_days_remaining === undefined ? '—' : `${Ui.qty(f.estimated_days_remaining)} days`}</td>
          <td>${status}</td>
        </tr>`;
    });
    return `
      <p>${Ui.esc(d.summary)}</p>
      ${miniTable(['Material', 'Usable', `Avg daily use`, `Need (${d.horizon_days} days)`, 'Stock lasts', 'Status'], rows)}
      <p class="cell-sub mt-2 mb-0">${Ui.esc(d.method || '')}</p>
      <p class="cell-sub mt-1 mb-0"><i class="bi bi-info-circle"></i> ${Ui.esc(d.uncertainty || '')}</p>`;
  }

  function auditDetail(d) {
    const discrepancies = d.discrepancies || [];
    const damaged = d.damaged_stock || [];
    const fifo = d.fifo_suggestions || [];

    const discrepancyHtml = discrepancies.length
      ? miniTable(
        ['Material', 'Counted', 'System', 'Difference', 'Review'],
        discrepancies.map((x) => `
          <tr>
            <td class="cell-main">${Ui.esc(x.item_name)}</td>
            <td>${Ui.qty(x.counted_quantity)} ${Ui.esc(Ui.shortUnit(x.unit))}</td>
            <td>${Ui.qty(x.system_quantity)} ${Ui.esc(Ui.shortUnit(x.unit))}</td>
            <td class="fw-semibold" style="color:var(--amber)">${Number(x.difference) > 0 ? '+' : '−'}${Ui.qty(Math.abs(Number(x.difference)))} ${Ui.esc(Ui.shortUnit(x.unit))}</td>
            <td>${Ui.countStatusBadge(x.review_status)}</td>
          </tr>`),
      )
      : Ui.empty('bi-check2-circle', 'No discrepancies', 'Recent physical counts match the system stock.');

    const damagedHtml = damaged.length
      ? miniTable(['Material', 'Damaged stock'], damaged.map((x) => `
          <tr><td class="cell-main">${Ui.esc(x.item_name)}</td><td>${Ui.qty(x.damaged_stock)} ${Ui.esc(Ui.shortUnit(x.unit))}</td></tr>`))
      : '<p class="cell-sub mb-0">No damaged stock is recorded.</p>';

    const fifoHtml = fifo.length
      ? miniTable(['Material', 'Lot', 'Received qty', 'Received on', 'Picking guidance'], fifo.map((x) => `
          <tr>
            <td class="cell-main">${Ui.esc(x.item_name)}</td>
            <td>${Ui.esc(x.lot_number)}</td>
            <td>${Ui.qty(x.received_quantity)} ${Ui.esc(Ui.shortUnit(x.unit))}</td>
            <td class="text-muted-2">${Ui.esc(Ui.date(x.received_on))}</td>
            <td><span class="badge-soft green">Oldest lot first</span></td>
          </tr>`))
      : '<p class="cell-sub mb-0">No lots recorded yet.</p>';

    return `
      <p>${Ui.esc(d.summary)}</p>
      <h6 class="fw-bold mt-3 mb-2">Physical count discrepancies</h6>
      ${discrepancyHtml}
      <h6 class="fw-bold mt-3 mb-2">Damaged stock</h6>
      ${damagedHtml}
      <h6 class="fw-bold mt-3 mb-2">FIFO lot suggestions</h6>
      ${fifoHtml}`;
  }

  function intelligenceDetail(d) {
    const fast = d.fast_moving || [];
    const slow = d.slow_moving || [];
    return `
      <p>${Ui.esc(d.summary)}</p>
      <div class="row g-2 mb-3">
        <div class="col-6">
          <div class="soft-card stat-card">
            <span class="icon-chip"><i class="bi bi-box-arrow-in-down"></i></span>
            <div><div class="stat-label">Received / returned (${d.period_days} days)</div><div class="stat-value">${Ui.qty(d.received_and_returned_usable)}</div></div>
          </div>
        </div>
        <div class="col-6">
          <div class="soft-card stat-card">
            <span class="icon-chip"><i class="bi bi-box-arrow-up"></i></span>
            <div><div class="stat-label">Issued to production (${d.period_days} days)</div><div class="stat-value">${Ui.qty(d.issued_usable)}</div></div>
          </div>
        </div>
      </div>
      <h6 class="fw-bold mb-2">Fast-moving materials</h6>
      ${fast.length
        ? miniTable(['Material', `Issued in ${d.period_days} days`], fast.map((x) => `
            <tr><td class="cell-main">${Ui.esc(x.item_name)}</td><td>${Ui.qty(x.issued_in_period)} ${Ui.esc(Ui.shortUnit(x.unit))}</td></tr>`))
        : '<p class="cell-sub mb-0">No issues in this period.</p>'}
      <h6 class="fw-bold mt-3 mb-2">Slow-moving materials (no issues in this period)</h6>
      ${slow.length
        ? miniTable(['Material', 'Issued (all time)'], slow.map((x) => `
            <tr><td class="cell-main">${Ui.esc(x.item_name)}</td><td>${Ui.qty(x.issued_total)} ${Ui.esc(Ui.shortUnit(x.unit))}</td></tr>`))
        : '<p class="cell-sub mb-0">Every active material had issues in this period.</p>'}
      ${d.note ? `<p class="cell-sub mt-3 mb-0">${Ui.esc(d.note)}</p>` : ''}`;
  }

  /* ---------- Pending approvals ---------- */

  function pendingListHtml(pending, canDecide, canViewApprovals) {
    if (!canViewApprovals) {
      return `
        <div class="inline-alert gray">
          <i class="bi bi-lock"></i>
          <div><strong>Only the Inventory Manager can approve pending requests.</strong><br>
          Ask an Inventory Manager to review them. Your submitted requests appear in Store Transactions.</div>
        </div>`;
    }
    if (!pending.length) {
      return Ui.empty('bi-check2-circle', 'No pending approvals', 'Everything is up to date. New requests will appear here.');
    }

    return pending.map((p) => {
      const item = state.items.find((i) => i.item_id === p.item_id);
      const positive = POSITIVE_TYPES.includes(p.transaction_type);
      let projection = '';
      if (p.stock_condition !== 'USABLE') {
        projection = '<div class="cell-sub mt-1">Damaged stock movement — usable stock is not affected.</div>';
      } else if (item) {
        const projected = Number(item.usable_stock) + (positive ? Number(p.quantity) : -Number(p.quantity));
        projection = `<div class="cell-sub mt-1">Projected usable stock after approval: <strong style="color:var(--ink)">${Ui.qty(projected)} ${Ui.esc(Ui.shortUnit(item.unit))}</strong></div>`;
      }
      return `
        <div class="approval-item">
          <div class="d-flex justify-content-between align-items-start gap-2">
            <div class="fw-semibold">${Ui.esc(p.transaction_ref)} · ${Ui.esc(Ui.typeLabel(p.transaction_type))}</div>
            ${Ui.txStatusBadge(p.status)}
          </div>
          <div class="text-muted-2 mt-1" style="font-size:.86rem">
            ${Ui.esc(p.item_name || '—')} · ${Ui.signed(p.transaction_type, p.quantity, p.unit)} · ${Ui.esc(Ui.date(p.transaction_date))}
          </div>
          ${p.reference_note ? `<div class="cell-sub mt-1">Note: ${Ui.esc(p.reference_note)}</div>` : ''}
          ${projection}
          ${canDecide ? `
            <input class="form-control form-control-sm mt-2" data-comment="${p.transaction_id}" maxlength="500" placeholder="Add a decision comment (optional)">
            <div class="d-flex justify-content-end gap-2 mt-2">
              <button class="btn btn-ghost btn-sm" type="button" data-reject="${p.transaction_id}">Reject</button>
              <button class="btn btn-brand btn-sm" type="button" data-approve="${p.transaction_id}">${APPROVE_LABELS[p.transaction_type] || 'Approve'}</button>
            </div>` : ''}
        </div>`;
    }).join('');
  }

  async function handleDecisionClick(event, root, pageEl) {
    const button = event.target.closest('[data-approve], [data-reject]');
    if (!button) return;
    const id = button.dataset.approve || button.dataset.reject;
    const decision = button.dataset.approve ? 'APPROVED' : 'REJECTED';
    const comment = root.querySelector(`[data-comment="${id}"]`);
    const actions = root.querySelectorAll(`[data-approve="${id}"], [data-reject="${id}"]`);
    actions.forEach((b) => { b.disabled = true; });
    const original = button.innerHTML;
    button.innerHTML = `<span class="spinner-border spinner-border-sm me-1" aria-hidden="true"></span>${decision === 'APPROVED' ? 'Approving…' : 'Rejecting…'}`;

    try {
      const result = await Api.post(`/approvals/${id}/decision`, {
        decision,
        decision_note: comment && comment.value.trim() ? comment.value.trim() : null,
      });
      Ui.toast(decision === 'APPROVED'
        ? `${result.transaction_ref} approved. Official stock is updated.`
        : `${result.transaction_ref} rejected. Stock did not change.`);
      await render(pageEl);
    } catch (err) {
      Ui.toast(err.message, 'error');
      button.innerHTML = original;
      actions.forEach((b) => { b.disabled = false; });
    }
  }

  /* ---------- Decision history ---------- */

  function decisionHistoryTable(history) {
    if (!history.length) {
      return Ui.empty('bi-journal-check', 'No decisions yet', 'Approved and rejected requests appear here.');
    }
    const rows = history.map((h) => `
      <tr>
        <td class="cell-main">${Ui.esc(h.transaction_ref)}</td>
        <td>${Ui.esc(h.item_name || '—')} · <span class="text-muted-2">${Ui.esc(Ui.typeLabel(h.transaction_type))}</span> ${Ui.signed(h.transaction_type, h.quantity, Ui.shortUnit(h.unit))}</td>
        <td>${Ui.esc(h.decided_by_name || '—')}</td>
        <td class="text-muted-2">${Ui.esc(Ui.dateTime(h.decided_at))}</td>
        <td class="text-muted-2">${h.decision_note ? Ui.esc(h.decision_note) : '—'}</td>
        <td>${Ui.decisionBadge(h.decision)}</td>
      </tr>`);
    return miniTable(['Reference', 'Request', 'Decided by', 'Timestamp', 'Decision note', 'Outcome'], rows);
  }

  return { render };
})();
