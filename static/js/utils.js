/**
 * Pulse Utilities – Shared JS functions for all pages
 */

// ─── Toast Notifications ───────────────────────────────────────────────────

function showToast(message, type = 'info', duration = 4000) {
  const container = document.getElementById('toast-container');
  if (!container) return;

  const icons = { success: '✅', error: '❌', info: 'ℹ️', warning: '⚠️' };
  const toast = document.createElement('div');
  toast.className = `toast ${type}`;
  toast.innerHTML = `<span>${icons[type] || 'ℹ️'}</span><span>${message}</span>`;
  container.appendChild(toast);

  setTimeout(() => {
    toast.style.animation = 'fadeOut 0.3s ease forwards';
    setTimeout(() => toast.remove(), 300);
  }, duration);
}

// ─── API Helpers ───────────────────────────────────────────────────────────

async function apiGet(url) {
  const resp = await fetch(url, { headers: { 'Accept': 'application/json' } });
  if (!resp.ok) throw new Error(`API error: ${resp.status}`);
  return resp.json();
}

async function apiPost(url, data = {}) {
  const resp = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': getCookie('csrftoken') },
    body: JSON.stringify(data),
  });
  const json = await resp.json();
  if (!resp.ok) throw new Error(json.error || `API error: ${resp.status}`);
  return json;
}

function getCookie(name) {
  let value = `; ${document.cookie}`;
  let parts = value.split(`; ${name}=`);
  if (parts.length === 2) return parts.pop().split(';').shift();
  return '';
}

// ─── Formatting ───────────────────────────────────────────────────────────

function formatCurrency(amount) {
  if (amount === null || amount === undefined || isNaN(amount)) return '₹0';
  const num = parseFloat(amount);
  if (num === 0) return '₹0';
  if (Math.abs(num) >= 10000000) return `₹${(num / 10000000).toFixed(1).replace(/\.0$/, '')}Cr`;
  if (Math.abs(num) >= 100000) return `₹${(num / 100000).toFixed(1).replace(/\.0$/, '')}L`;
  if (Math.abs(num) >= 1000) return `₹${(num / 1000).toFixed(1).replace(/\.0$/, '')}K`;
  return `₹${num.toFixed(0)}`;
}

function formatCurrencyFull(amount) {
  if (amount === null || amount === undefined || isNaN(amount)) return '₹0';
  return new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', minimumFractionDigits: 0, maximumFractionDigits: 2 }).format(amount);
}

function formatPct(value) { return `${parseFloat(value).toFixed(1)}%`; }

function formatDate(isoStr) {
  if (!isoStr) return 'N/A';
  return new Date(isoStr).toLocaleString('en-US', { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });
}

function formatRelativeTime(isoStr) {
  if (!isoStr) return 'N/A';
  const now = new Date();
  const then = new Date(isoStr);
  const diffMs = now - then;
  const diffMins = Math.floor(diffMs / 60000);
  const diffHours = Math.floor(diffMins / 60);
  const diffDays = Math.floor(diffHours / 24);
  if (diffDays > 0) return `${diffDays}d ago`;
  if (diffHours > 0) return `${diffHours}h ago`;
  if (diffMins > 0) return `${diffMins}m ago`;
  return 'Just now';
}

// ─── Severity / Status Badges ──────────────────────────────────────────────

function severityBadge(severity) {
  const map = {
    critical: ['badge-critical', '🔴 Critical'],
    high: ['badge-high', '🟠 High'],
    medium: ['badge-medium', '🟡 Medium'],
    low: ['badge-low', '🟢 Low'],
  };
  const [cls, label] = map[severity] || ['badge-blue', severity];
  return `<span class="badge ${cls}">${label}</span>`;
}

function statusBadge(status) {
  const map = {
    detected: ['badge-medium', '🔍 Detected'],
    investigating: ['badge-blue', '🔬 Investigating'],
    simulating: ['badge-blue', '⚡ Simulating'],
    deciding: ['badge-purple', '🧠 Deciding'],
    awaiting_approval: ['badge-high', '👤 Awaiting Approval'],
    acting: ['badge-high', '⚙️ Acting'],
    verifying: ['badge-blue', '✅ Verifying'],
    resolved: ['badge-resolved', '✅ Resolved'],
    learning: ['badge-purple', '📚 Learning'],
    closed: ['badge-resolved', '🔒 Closed'],
  };
  const [cls, label] = map[status] || ['badge-blue', status];
  return `<span class="badge ${cls}">${label}</span>`;
}

function riskBadge(risk) {
  const map = {
    high: ['badge-critical', '⚠️ High Risk'],
    medium: ['badge-medium', '⚡ Medium Risk'],
    low: ['badge-low', '✓ Low Risk'],
  };
  const [cls, label] = map[risk] || ['badge-blue', risk];
  return `<span class="badge ${cls}">${label}</span>`;
}

// ─── Mini SVG Sparkline ───────────────────────────────────────────────────

function renderSparkline(canvasId, values, color = '#3b82f6') {
  const canvas = document.getElementById(canvasId);
  if (!canvas || !values || values.length < 2) return;

  const ctx = canvas.getContext('2d');
  const w = canvas.width;
  const h = canvas.height;

  const min = Math.min(...values);
  const max = Math.max(...values);
  const range = max - min || 1;

  ctx.clearRect(0, 0, w, h);

  // Gradient fill
  const gradient = ctx.createLinearGradient(0, 0, 0, h);
  gradient.addColorStop(0, color + '40');
  gradient.addColorStop(1, color + '00');

  ctx.beginPath();
  values.forEach((v, i) => {
    const x = (i / (values.length - 1)) * w;
    const y = h - ((v - min) / range) * h * 0.85 - 4;
    i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
  });

  // Complete fill path
  const lastX = w;
  const lastY = h - ((values[values.length - 1] - min) / range) * h * 0.85 - 4;
  ctx.lineTo(lastX, h);
  ctx.lineTo(0, h);
  ctx.closePath();
  ctx.fillStyle = gradient;
  ctx.fill();

  // Line
  ctx.beginPath();
  values.forEach((v, i) => {
    const x = (i / (values.length - 1)) * w;
    const y = h - ((v - min) / range) * h * 0.85 - 4;
    i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
  });
  ctx.strokeStyle = color;
  ctx.lineWidth = 2;
  ctx.lineJoin = 'round';
  ctx.stroke();
}

// ─── Button Loading State ──────────────────────────────────────────────────

function setButtonLoading(btn, loading, originalText = null) {
  if (loading) {
    btn.dataset.originalText = btn.innerHTML;
    btn.innerHTML = `<span class="spinner"></span> Processing...`;
    btn.disabled = true;
  } else {
    btn.innerHTML = originalText || btn.dataset.originalText;
    btn.disabled = false;
  }
}

// ─── Confidence Bar ───────────────────────────────────────────────────────

function confidenceBar(pct, color = '#3b82f6') {
  return `
    <div class="progress-bar">
      <div class="progress-fill" style="width:${pct}%;background:${color}" data-pct="${pct}"></div>
    </div>`;
}

// Animate progress bars on load
function animateProgressBars() {
  document.querySelectorAll('.progress-fill[data-pct]').forEach(el => {
    const pct = el.dataset.pct;
    el.style.width = '0%';
    setTimeout(() => { el.style.width = pct + '%'; }, 100);
  });
}

window.addEventListener('DOMContentLoaded', animateProgressBars);
