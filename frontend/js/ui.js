/* Shared UI helpers: escaping, formatting, labels, toasts, modal and confirm. */

const Ui = (() => {
  const ROLE_LABELS = {
    ADMIN: 'Admin',
    INVENTORY_MANAGER: 'Inventory Manager',
    INVENTORY_OFFICER: 'Inventory Officer',
  };

  const CATEGORY_LABELS = {
    WOVEN_FABRIC: 'Woven Fabric',
    SEWING_THREAD: 'Sewing Thread',
    BUTTON: 'Button',
    ZIPPER: 'Zipper',
  };

  const CATEGORY_ICONS = {
    WOVEN_FABRIC: 'bi-grid-3x3-gap',
    SEWING_THREAD: 'bi-layers',
    BUTTON: 'bi-record-circle',
    ZIPPER: 'bi-arrow-down-up',
  };

  const TYPE_LABELS = {
    OPENING: 'Opening stock',
    RECEIPT: 'Receive material',
    ISSUE: 'Issue to production',
    RETURN: 'Material return',
    ADJUSTMENT_IN: 'Stock correction',
    ADJUSTMENT_OUT: 'Stock correction',
  };

  const SHORT_UNITS = { meter: 'm', metre: 'm', cone: 'cones', piece: 'pcs', pcs: 'pcs', roll: 'rolls' };

  function esc(value) {
    return String(value === null || value === undefined ? '' : value)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function qty(value) {
    const num = Number(value);
    if (!Number.isFinite(num)) return '0';
    return num.toLocaleString('en-US', { maximumFractionDigits: 3 });
  }

  function unit(value) {
    return value ? String(value) : '';
  }

  function shortUnit(value) {
    if (!value) return '';
    return SHORT_UNITS[String(value).toLowerCase()] || String(value).toLowerCase();
  }

  function date(iso) {
    if (!iso) return '—';
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return '—';
    return d.toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' });
  }

  function dateTime(iso) {
    if (!iso) return '—';
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return '—';
    const day = d.toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' });
    const time = d.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit', hour12: false });
    return `${day} · ${time}`;
  }

  const roleLabel = (role) => ROLE_LABELS[role] || role || '';
  const categoryLabel = (category) => CATEGORY_LABELS[category] || category || '';
  const catIcon = (category) => `<i class="bi ${CATEGORY_ICONS[category] || 'bi-box'}"></i>`;
  const typeLabel = (type) => TYPE_LABELS[type] || String(type || '').replace(/_/g, ' ');

  function signed(type, quantity, unitName) {
    const positive = ['OPENING', 'RECEIPT', 'RETURN', 'ADJUSTMENT_IN'].includes(type);
    const sign = positive ? '+' : '−';
    return `${sign}${qty(quantity)} ${esc(unitName || '')}`.trim();
  }

  function txStatusBadge(status) {
    switch (status) {
      case 'APPROVED': return '<span class="badge-soft green">Posted</span>';
      case 'PENDING': return '<span class="badge-soft amber">Pending</span>';
      case 'REJECTED': return '<span class="badge-soft red">Rejected</span>';
      case 'CANCELLED': return '<span class="badge-soft gray">Cancelled</span>';
      default: return `<span class="badge-soft gray">${esc(status)}</span>`;
    }
  }

  function decisionBadge(decision) {
    if (decision === 'APPROVED') return '<span class="badge-soft green">Approved</span>';
    if (decision === 'REJECTED') return '<span class="badge-soft red">Rejected</span>';
    return `<span class="badge-soft gray">${esc(decision || '—')}</span>`;
  }

  function countStatusBadge(status) {
    switch (status) {
      case 'REVIEWED': return '<span class="badge-soft green">Reviewed</span>';
      case 'PENDING': return '<span class="badge-soft amber">Pending review</span>';
      case 'REJECTED': return '<span class="badge-soft red">Rejected</span>';
      default: return `<span class="badge-soft gray">${esc(status)}</span>`;
    }
  }

  function pageHeader({ eyebrow, title, subtitle, right = '' }) {
    return `
      <div class="page-head">
        <div>
          <div class="eyebrow">${esc(eyebrow)}</div>
          <h1 class="page-title">${esc(title)}</h1>
          ${subtitle ? `<p class="page-sub">${esc(subtitle)}</p>` : ''}
        </div>
        ${right ? `<div class="page-head-right">${right}</div>` : ''}
      </div>`;
  }

  function loading(text = 'Loading…') {
    return `
      <div class="loading-state" role="status" aria-live="polite">
        <div class="spinner-border text-success" style="width:2rem;height:2rem" aria-hidden="true"></div>
        <span>${esc(text)}</span>
      </div>`;
  }

  function empty(icon, title, text = '') {
    return `
      <div class="empty-state">
        <i class="bi ${icon}"></i>
        <strong>${esc(title)}</strong>
        ${text ? `<span>${esc(text)}</span>` : ''}
      </div>`;
  }

  function errorBlock(message) {
    return `
      <div class="section-card" style="margin-top:12px">
        <div class="inline-alert red">
          <i class="bi bi-exclamation-octagon"></i>
          <div><strong>Something went wrong.</strong><br>${esc(message)}</div>
        </div>
      </div>`;
  }

  /* ---------- Toasts ---------- */
  function toast(message, type = 'success') {
    const root = document.getElementById('toast-root');
    if (!root) return;
    const el = document.createElement('div');
    el.className = `toast app-toast toast-${type === 'error' ? 'danger' : type}`;
    el.setAttribute('role', 'alert');
    el.setAttribute('aria-live', 'assertive');
    el.setAttribute('aria-atomic', 'true');
    const icon = type === 'error' ? 'bi-exclamation-circle' : (type === 'warning' ? 'bi-exclamation-triangle' : 'bi-check-circle');
    el.innerHTML = `
      <div class="d-flex">
        <div class="toast-body"><i class="bi ${icon}"></i><span>${esc(message)}</span></div>
        <button type="button" class="btn-close ${type === 'warning' ? '' : 'btn-close-white'} me-2 m-auto" data-bs-dismiss="toast" aria-label="Close"></button>
      </div>`;
    root.appendChild(el);
    const instance = bootstrap.Toast.getOrCreateInstance(el, { delay: type === 'error' ? 6000 : 4000 });
    el.addEventListener('hidden.bs.toast', () => el.remove());
    instance.show();
  }

  /* ---------- Modal ---------- */
  let modalInstance = null;

  function openModal({ title, body, footer = '', size = '', onClose = null }) {
    const dialog = document.getElementById('app-modal-dialog');
    dialog.className = `modal-dialog modal-dialog-centered modal-dialog-scrollable ${size}`.trim();
    document.getElementById('app-modal-title').textContent = title || '';
    document.getElementById('app-modal-body').innerHTML = body || '';
    document.getElementById('app-modal-footer').innerHTML = footer || '';
    const el = document.getElementById('app-modal');
    modalInstance = bootstrap.Modal.getOrCreateInstance(el);
    if (onClose) {
      el.addEventListener('hidden.bs.modal', function handler() {
        el.removeEventListener('hidden.bs.modal', handler);
        onClose();
      });
    }
    modalInstance.show();
    return el;
  }

  function closeModal() {
    const el = document.getElementById('app-modal');
    const instance = bootstrap.Modal.getOrCreateInstance(el);
    if (instance._isTransitioning) {
      // A hide request during the opening animation is ignored by Bootstrap.
      el.addEventListener('shown.bs.modal', () => instance.hide(), { once: true });
    } else {
      instance.hide();
    }
  }

  function setModalBody(html) {
    document.getElementById('app-modal-body').innerHTML = html || '';
  }

  function setModalFooter(html) {
    document.getElementById('app-modal-footer').innerHTML = html || '';
  }

  /* ---------- Small utilities ---------- */
  function buttonBusy(button, busy, busyLabel) {
    if (!button) return;
    if (busy) {
      button.dataset.label = button.innerHTML;
      button.disabled = true;
      button.innerHTML = `<span class="spinner-border spinner-border-sm me-1" aria-hidden="true"></span>${esc(busyLabel || 'Working…')}`;
    } else {
      button.disabled = false;
      if (button.dataset.label) button.innerHTML = button.dataset.label;
    }
  }

  function debounce(fn, wait = 200) {
    let timer = null;
    return function debounced(...args) {
      clearTimeout(timer);
      timer = setTimeout(() => fn.apply(this, args), wait);
    };
  }

  function todayInput() {
    const now = new Date();
    const offset = now.getTimezoneOffset();
    return new Date(now.getTime() - offset * 60000).toISOString().slice(0, 10);
  }

  return {
    esc, qty, unit, shortUnit, date, dateTime,
    roleLabel, categoryLabel, catIcon, typeLabel, signed,
    txStatusBadge, decisionBadge, countStatusBadge,
    pageHeader, loading, empty, errorBlock,
    toast, openModal, closeModal, setModalBody, setModalFooter,
    buttonBusy, debounce, todayInput,
  };
})();
