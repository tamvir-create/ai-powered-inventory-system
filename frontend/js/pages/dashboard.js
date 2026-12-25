/* Dashboard view: stock cards, attention list, AI brief, recent movements. */

const DashboardPage = {
  async render(el) {
    el.innerHTML = Ui.loading();
    const data = await Api.get('/dashboard/summary');

    const cards = data.stock_cards || [];
    const low = data.low_stock_alerts || [];
    const pendingCount = data.pending_approval_count || 0;
    const movements = data.recent_movements || [];

    const stockCardsHtml = cards.length
      ? cards.map(stockCard).join('')
      : `<div class="col-12">${Ui.empty('bi-box-seam', 'No active materials', 'Add materials from the Inventory page.')}</div>`;

    const attentionHtml = buildAttention(low, pendingCount);
    const brief = buildBrief(low, data.ai_summary);

    el.innerHTML = `
      ${Ui.pageHeader({
        eyebrow: 'STORE OVERVIEW',
        title: 'Dashboard',
        subtitle: 'Monitor usable stock, recent movements, and requests awaiting approval.',
        right: `<span class="date-chip"><i class="bi bi-calendar3"></i>${Ui.esc(Ui.date(new Date().toISOString()))}</span>`,
      })}

      <div class="row g-3 mb-3">${stockCardsHtml}</div>

      <div class="row g-3 mb-3">
        <div class="col-lg-6">
          <div class="section-card h-100">
            <div class="section-head">
              <h2 class="section-title">Needs attention</h2>
              <a href="#/ai" class="btn-link-soft">Open approval center <i class="bi bi-arrow-right"></i></a>
            </div>
            ${attentionHtml}
          </div>
        </div>
        <div class="col-lg-6">${brief}</div>
      </div>

      <div class="section-card">
        <div class="section-head">
          <h2 class="section-title">Recent movements</h2>
          <a href="#/transactions" class="btn-link-soft">View store transactions <i class="bi bi-arrow-right"></i></a>
        </div>
        ${movementsTable(movements)}
      </div>`;
  },
};

function stockCard(card) {
  const low = card.is_low_stock;
  const unitShort = Ui.shortUnit(card.unit);
  return `
    <div class="col-6 col-xl-3">
      <div class="soft-card h-100">
        <div class="d-flex justify-content-between align-items-start gap-2">
          <span class="icon-chip">${Ui.catIcon(card.category)}</span>
          <span class="badge-soft ${low ? 'amber' : 'green'}">${low ? 'Low stock' : 'Healthy'}</span>
        </div>
        <div class="mt-3 fw-semibold text-truncate" title="${Ui.esc(card.item_name)}">${Ui.esc(card.item_name)}</div>
        <div class="stock-value">${Ui.qty(card.usable_stock)} <span class="stock-unit">${Ui.esc(unitShort)}</span></div>
        <div class="text-muted-2" style="font-size:.8rem">Minimum: ${Ui.qty(card.minimum_stock)} ${Ui.esc(unitShort)}</div>
      </div>
    </div>`;
}

function buildAttention(low, pendingCount) {
  const items = [];

  low.forEach((item) => {
    const unitShort = Ui.shortUnit(item.unit);
    items.push(`
      <a class="attention-item" href="#/inventory">
        <span class="icon-chip amber"><i class="bi bi-exclamation-triangle"></i></span>
        <div class="att-body">
          <div class="att-title">${Ui.esc(item.item_name)} is below minimum</div>
          <div class="att-sub">${Ui.qty(item.usable_stock)} ${Ui.esc(unitShort)} usable · minimum ${Ui.qty(item.minimum_stock)} ${Ui.esc(unitShort)}</div>
        </div>
        <span class="badge-soft amber">Low stock</span>
      </a>`);
  });

  if (pendingCount > 0) {
    items.push(`
      <a class="attention-item" href="#/ai">
        <span class="icon-chip"><i class="bi bi-calendar-check"></i></span>
        <div class="att-body">
          <div class="att-title">${pendingCount} request${pendingCount === 1 ? '' : 's'} awaiting approval</div>
          <div class="att-sub">Open the approval center to review and decide.</div>
        </div>
        <span class="badge-soft amber">Pending</span>
      </a>`);
  }

  if (!items.length) {
    return `
      <div class="attention-item" style="border:0">
        <span class="icon-chip"><i class="bi bi-check2-circle"></i></span>
        <div class="att-body">
          <div class="att-title">Nothing needs attention</div>
          <div class="att-sub">All materials are above minimum and no requests are pending.</div>
        </div>
      </div>`;
  }
  return items.join('');
}

function buildBrief(low, aiSummary) {
  let headline = 'Stock levels look healthy';
  if (low.length) {
    const first = low[0];
    if (Number(first.usable_stock) <= 0) headline = `Restock ${first.item_name} now`;
    else headline = `Prioritise a ${Ui.shortUnit(first.unit) === 'cones' ? 'thread' : Ui.categoryLabel(first.category).toLowerCase()} restock`;
    if (low.length > 1) headline = `${headline} (${low.length} materials low)`;
  }
  const body = aiSummary || 'AI agents review stock levels and recent movements. Their findings appear here as advice for the Inventory Manager.';
  return `
    <div class="ai-brief">
      <div class="ai-brief-head"><i class="bi bi-stars"></i> AI STOCK BRIEF</div>
      <h3>${Ui.esc(headline)}</h3>
      <p>${Ui.esc(body)}</p>
      <div class="brief-note">Advisory only · Inventory Manager makes final decisions</div>
    </div>`;
}

function movementsTable(movements) {
  if (!movements.length) {
    return Ui.empty('bi-arrow-left-right', 'No stock movements yet', 'Record a receipt or an opening stock entry to see recent movements here.');
  }
  const rows = movements.map((m) => {
    const positive = ['OPENING', 'RECEIPT', 'RETURN', 'ADJUSTMENT_IN'].includes(m.transaction_type);
    return `
      <tr>
        <td class="cell-main">${Ui.esc(m.transaction_ref)}</td>
        <td>${Ui.esc(m.item_name || '—')}</td>
        <td class="text-muted-2">${Ui.esc(Ui.typeLabel(m.transaction_type))}</td>
        <td class="${positive ? 'qty-in' : 'qty-out'}">${Ui.signed(m.transaction_type, m.quantity, Ui.shortUnit(m.unit))}</td>
        <td class="text-muted-2">${Ui.esc(Ui.date(m.transaction_date))}</td>
        <td>${Ui.txStatusBadge(m.status)}</td>
      </tr>`;
  }).join('');
  return `
    <div class="table-wrap">
      <table class="table-clean">
        <thead>
          <tr><th>Reference</th><th>Material</th><th>Movement</th><th>Quantity</th><th>Date</th><th>Status</th></tr>
        </thead>
        <tbody>${rows}</tbody>
      </table>
    </div>`;
}
