'use strict';

const API = '/api';
const brainIcons = ['↗', '🚀', '〰', '✣', '💧', '☻', '▤', '⌘', '▥', '⬡', '◷', '⟳', '⇅', '🧠', 'AI', '⚛'];
const brainColors = ['#22b8ff', '#19a9ff', '#00e1ff', '#7e6bff', '#14ddff', '#39e29a', '#f1c52d', '#c8e7ff', '#1db1ff', '#d8eaf4', '#42cbff', '#a9d6f5', '#48bfff', '#00e6ff', '#38c5ff', '#74baff'];

let appState = null;
let chartData = null;
let selectedSymbol = 'EURUSD';
let selectedTimeframe = 'M15';
let selectedPositionTicket = null;
let currentTradeAction = 'BUY';
let activeAssetGroup = 'FOREX';
let pollTimer = null;
let chartPollTimer = null;
const sparkHistory = {
  balance: [], equity: [], profit: [], today: [], win: [], factor: [], confidence: [], drawdown: []
};

const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];

async function api(path, options = {}) {
  const init = {
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    ...options,
  };
  const response = await fetch(`${API}${path}`, init);
  let payload;
  try { payload = await response.json(); } catch { payload = { ok: false, message: `HTTP ${response.status}` }; }
  if (!response.ok || !payload.ok) throw new Error(payload.message || 'Request failed');
  return payload.data;
}

function fmtMoney(value, currency = 'USD') {
  const amount = Number(value || 0);
  const symbol = currency === 'USD' ? '$' : `${currency} `;
  return `${symbol} ${amount.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

function fmtPrice(value, symbol = selectedSymbol) {
  const n = Number(value || 0);
  let digits = 5;
  if (symbol.endsWith('JPY')) digits = 3;
  if (['XAUUSD', 'XAGUSD', 'UKOIL', 'USOIL', 'ETHUSD'].includes(symbol)) digits = 2;
  if (symbol === 'BTCUSD') digits = 1;
  return n.toLocaleString('en-US', { minimumFractionDigits: digits, maximumFractionDigits: digits, useGrouping: symbol === 'BTCUSD' });
}

function escapeHtml(value) {
  return String(value).replace(/[&<>'"]/g, char => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', "'": '&#39;', '"': '&quot;' }[char]));
}

function scoreColor(score) {
  if (score >= 90) return '#18ee77';
  if (score >= 70) return '#f5b51b';
  if (score >= 50) return '#ff9d22';
  return '#ff3d48';
}

function directionColor(direction) {
  if (direction === 'BUY') return '#18ee77';
  if (direction === 'SELL') return '#ff3d48';
  return '#9eb0bc';
}

function toast(title, message = '', type = 'success') {
  const stack = $('#toastStack');
  const element = document.createElement('div');
  element.className = `toast ${type === 'error' ? 'error' : ''}`;
  element.innerHTML = `<strong>${escapeHtml(title)}</strong>${message ? `<p>${escapeHtml(message)}</p>` : ''}`;
  stack.appendChild(element);
  setTimeout(() => element.remove(), 4200);
}

function setView(name) {
  $$('.view').forEach(view => view.classList.toggle('active', view.id === `view-${name}`));
  $$('.nav-item').forEach(item => item.classList.toggle('active', item.dataset.view === name));
  $('#sidebar').classList.remove('open');
  window.scrollTo({ top: 0, behavior: 'smooth' });
  if (name === 'analytics') drawAnalyticsSparklines();
  if (name === 'sessions') renderSessionPage();
}

async function refreshState({ silent = true } = {}) {
  try {
    appState = await api('/state');
    renderState();
    if (!silent) toast('อัปเดตสำเร็จ', 'ข้อมูล Dashboard เป็นปัจจุบันแล้ว');
  } catch (error) {
    $('#connectionText').textContent = 'OFFLINE';
    $('#connectionText').style.color = '#ff3d48';
    if (!silent) toast('เชื่อมต่อ Backend ไม่สำเร็จ', error.message, 'error');
  }
}

async function refreshChart() {
  try {
    chartData = await api(`/chart?symbol=${encodeURIComponent(selectedSymbol)}&timeframe=${encodeURIComponent(selectedTimeframe)}`);
    drawTradingChart($('#tradingChart'), chartData);
    updateChartLabels();
  } catch (error) {
    toast('โหลดกราฟไม่สำเร็จ', error.message, 'error');
  }
}

function renderState() {
  if (!appState) return;
  renderConnection();
  renderMetrics();
  renderSymbolOptions();
  renderPositions();
  renderSessions();
  renderSignals();
  renderAssets();
  renderPriorities();
  renderBrains();
  renderMarketsPage();
  renderPositionsPage();
  renderBrainPage();
  renderRiskControls();
  renderTelegramSettings();
  renderAnalytics();
}

function renderConnection() {
  const connected = Boolean(appState.connected);
  const text = $('#connectionText');
  text.textContent = connected ? 'CONNECTED' : 'OFFLINE';
  text.style.color = connected ? '#18ee77' : '#ff3d48';
  $('#settingsConnectionDot').style.background = connected ? '#18ee77' : '#ff3d48';
  $('#settingsConnectionDot').style.boxShadow = `0 0 13px ${connected ? '#18ee77' : '#ff3d48'}`;
  $('#settingsConnectionTitle').textContent = `${appState.mode} MODE`;
  $('#settingsConnectionMessage').textContent = connected ? `Connected: ${appState.server}` : appState.server;
}

function pushHistory(key, value, max = 32) {
  const list = sparkHistory[key];
  list.push(Number(value || 0));
  while (list.length < 12) list.unshift(Number(value || 0) * (0.97 + Math.random() * 0.03));
  if (list.length > max) list.shift();
}

function renderMetrics() {
  const account = appState.account;
  $('#metricBalance').textContent = fmtMoney(account.balance, account.currency);
  $('#metricEquity').textContent = fmtMoney(account.equity, account.currency);
  $('#metricProfit').textContent = fmtMoney(account.total_profit, account.currency);
  $('#metricToday').textContent = fmtMoney(account.today_profit, account.currency);
  $('#profitPct').textContent = `${account.total_profit >= 0 ? '+' : ''}${((account.total_profit / Math.max(1, account.balance)) * 100).toFixed(2)}%`;
  $('#todayPct').textContent = `${account.today_profit >= 0 ? '+' : ''}${((account.today_profit / Math.max(1, account.balance)) * 100).toFixed(2)}%`;
  $('#buyRatio').textContent = `${appState.buy_sell_ratio.buy}%`;
  $('#sellRatio').textContent = `${appState.buy_sell_ratio.sell}%`;
  $('#buyRatioBar').style.width = `${appState.buy_sell_ratio.buy}%`;
  $('#sellRatioBar').style.width = `${appState.buy_sell_ratio.sell}%`;

  // ——— เปลี่ยนสี card ตาม profit +/− ———
  const profitPositive = Number(account.total_profit) >= 0;
  const todayPositive  = Number(account.today_profit)  >= 0;
  const profitCard = $('#metricProfit').closest('article');
  const todayCard  = $('#metricToday').closest('article');

  // TOTAL PROFIT card
  profitCard.className = `metric-card ${profitPositive ? 'green' : 'red'}`;
  $('#metricProfit').style.color    = profitPositive ? '#18ee77' : '#ff3d48';
  $('#profitPct').style.color       = profitPositive ? '#18ee77' : '#ff3d48';

  // TODAY'S PROFIT card
  todayCard.className = `metric-card ${todayPositive ? 'green' : 'red'}`;
  $('#metricToday').style.color     = todayPositive ? '#18ee77' : '#ff3d48';
  $('#todayPct').style.color        = todayPositive ? '#18ee77' : '#ff3d48';

  pushHistory('balance', account.balance);
  pushHistory('equity', account.equity);
  pushHistory('profit', account.total_profit);
  pushHistory('today', account.today_profit);
  drawSparkline($('#sparkBalance'), sparkHistory.balance, '#20a9ff');
  drawSparkline($('#sparkEquity'), sparkHistory.equity, '#20a9ff');
  // สี sparkline ຕามค่า profit
  drawSparkline($('#sparkProfit'), sparkHistory.profit, profitPositive ? '#18ee77' : '#ff3d48');
  drawSparkline($('#sparkToday'),  sparkHistory.today,  todayPositive  ? '#18ee77' : '#ff3d48');
}

function renderSymbolOptions() {
  const symbolSelect = $('#symbolSelect');
  const modalSymbol = $('#modalSymbol');
  const values = appState.assets.map(a => a.symbol);
  if (symbolSelect.options.length !== values.length) {
    symbolSelect.innerHTML = values.map(s => `<option value="${s}">${s}</option>`).join('');
    modalSymbol.innerHTML = symbolSelect.innerHTML;
  }
  symbolSelect.value = selectedSymbol;
  modalSymbol.value = selectedSymbol;
}

function renderPositions() {
  const positions = appState.positions || [];
  const body = $('#positionsBody');
  body.innerHTML = positions.slice(0, 6).map(pos => {
    const profitClass = Number(pos.profit) >= 0 ? 'profit-positive' : 'profit-negative';
    const selected = Number(pos.ticket) === Number(selectedPositionTicket) ? ' class="selected-row"' : '';
    return `<tr data-ticket="${pos.ticket}"${selected}>
      <td>${escapeHtml(pos.symbol)}</td><td class="direction-${pos.direction.toLowerCase()}">${pos.direction}</td><td>${Number(pos.lot).toFixed(2)}</td>
      <td>${fmtPrice(pos.entry, pos.symbol)}</td><td>${fmtPrice(pos.sl, pos.symbol)}</td><td>${fmtPrice(pos.tp, pos.symbol)}</td>
      <td class="${profitClass}">${Number(pos.profit) >= 0 ? '+' : ''}${Number(pos.profit).toFixed(2)}</td></tr>`;
  }).join('') || '<tr><td colspan="7">No open positions</td></tr>';
  const total = positions.reduce((sum, pos) => sum + Number(pos.profit || 0), 0);
  $('#positionsTotal').textContent = `${total >= 0 ? '+' : ''}${total.toFixed(2)} USD`;
  $('#positionsTotal').className = total >= 0 ? 'profit-positive' : 'profit-negative';
  if (!selectedPositionTicket && positions[0]) selectedPositionTicket = positions[0].ticket;
}

function renderPositionsPage() {
  const positions = appState.positions || [];
  $('#positionCount').textContent = `${positions.length} positions`;
  $('#positionsFullBody').innerHTML = positions.map(pos => `<tr>
    <td>#${pos.ticket}</td><td><strong>${escapeHtml(pos.symbol)}</strong></td><td class="direction-${pos.direction.toLowerCase()}">${pos.direction}</td>
    <td>${Number(pos.lot).toFixed(2)}</td><td>${fmtPrice(pos.entry, pos.symbol)}</td><td>${fmtPrice(pos.sl, pos.symbol)}</td><td>${fmtPrice(pos.tp, pos.symbol)}</td>
    <td class="${Number(pos.profit) >= 0 ? 'profit-positive' : 'profit-negative'}">${Number(pos.profit) >= 0 ? '+' : ''}${Number(pos.profit).toFixed(2)}</td>
    <td><button class="row-action" data-close-ticket="${pos.ticket}">Close</button></td></tr>`).join('') || '<tr><td colspan="9">No open positions</td></tr>';
  const pending = appState.pending_orders || [];
  $('#pendingCount').textContent = `${pending.length} orders`;
  $('#pendingBody').innerHTML = pending.map(order => `<tr><td>#${order.ticket}</td><td>${order.symbol}</td><td>${order.order_type}</td><td>${Number(order.lot).toFixed(2)}</td><td>${fmtPrice(order.price, order.symbol)}</td><td>${fmtPrice(order.sl, order.symbol)}</td><td>${fmtPrice(order.tp, order.symbol)}</td></tr>`).join('') || '<tr><td colspan="7">No pending orders</td></tr>';
}

function sessionBarStyle(startStr, endStr) {
  const parseH = s => { const [h, m] = (s || '0:0').split(':').map(Number); return h + (m || 0) / 60; };
  const start = parseH(startStr);
  let end = parseH(endStr);
  if (end < start) end += 24;
  const left = (start / 24) * 100;
  const width = Math.min(100 - left, ((end - start) / 24) * 100);
  return `margin-left:${left.toFixed(1)}%;width:${width.toFixed(1)}%`;
}

function renderSessions() {
  $('#sessionRows').innerHTML = appState.sessions.map(session => `<div class="session-row"><b>${session.name}</b><span class="session-track"><i style="${sessionBarStyle(session.start, session.end)}"></i></span><small>${session.start} - ${session.end}</small></div>`).join('');
  const now = new Date();
  const localHour = now.getHours() + now.getMinutes() / 60;
  $('#sessionNow').style.left = `${(localHour / 24) * 100}%`;
  renderSessionPage();
}

function renderSessionPage() {
  if (!appState) return;
  const timezones = [
    { name: 'Sydney', offset: 10, zone: 'Australia/Sydney' },
    { name: 'Tokyo', offset: 9, zone: 'Asia/Tokyo' },
    { name: 'London', offset: 1, zone: 'Europe/London' },
    { name: 'New York', offset: -4, zone: 'America/New_York' },
  ];
  const now = new Date();
  $('#worldClocks').innerHTML = timezones.map(item => {
    let time;
    try {
      time = new Intl.DateTimeFormat('en-GB', { timeZone: item.zone, hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false }).format(now);
    } catch {
      const utc = now.getTime() + (now.getTimezoneOffset() * 60000);
      const targetDate = new Date(utc + item.offset * 3600000);
      const hh = String(targetDate.getHours()).padStart(2, '0');
      const mm = String(targetDate.getMinutes()).padStart(2, '0');
      const ss = String(targetDate.getSeconds()).padStart(2, '0');
      time = `${hh}:${mm}:${ss}`;
    }
    return `<div class="world-clock"><h3>${item.name}</h3><strong>${time}</strong><small>Forex Session</small></div>`;
  }).join('');
  const colors = ['#1597eb', '#18d36d', '#f0b421', '#f23d48'];
  $('#sessionTimelineLarge').innerHTML = appState.sessions.map((session, idx) => `<div class="session-large-row" style="--session-color:${colors[idx]}"><b>${session.name}</b><span class="bar"><i style="${sessionBarStyle(session.start, session.end)}"></i></span><small>${session.start} — ${session.end} (เวลาไทย)</small></div>`).join('');
  
  if (appState.settings && appState.settings.trading_hours) {
    if (document.activeElement !== $('#tradeTimeStart')) $('#tradeTimeStart').value = appState.settings.trading_hours.start;
    if (document.activeElement !== $('#tradeTimeEnd')) $('#tradeTimeEnd').value = appState.settings.trading_hours.end;
  }
}

function renderSignals() {
  const ranked = [...appState.assets].filter(a => a.enabled).sort((a, b) => b.score - a.score);
  $('#signalGauges').innerHTML = ranked.slice(0, 5).map(asset => gaugeHtml(asset)).join('');
  $('#signalTable').innerHTML = ranked.map((asset, idx) => `<div class="signal-row">
    <strong>${idx + 1}. ${asset.symbol}</strong><span class="${asset.direction === 'BUY' ? 'direction-buy' : 'direction-sell'}">${asset.direction}</span>
    <span class="signal-bar"><i style="width:${asset.score}%;background:${directionColor(asset.direction)}"></i></span>
    <b class="signal-score" style="color:${directionColor(asset.direction)}">${asset.score}%</b>
    <small>${fmtPrice(asset.price, asset.symbol)}</small><small>${asset.group}</small></div>`).join('');
  $('#bigGaugeStack').innerHTML = ranked.slice(0, 4).map(asset => `<div class="big-gauge-item">${gaugeHtml(asset, true)}<div><h4>${asset.symbol} — <span class="${asset.direction === 'BUY' ? 'direction-buy' : 'direction-sell'}">${asset.direction}</span></h4><p>AI 16 Brains average ${asset.brain_average}% · ${asset.group}</p></div></div>`).join('');
  $('#signalsUpdated').textContent = new Date().toLocaleTimeString('th-TH');
}

function gaugeHtml(asset, withoutWrap = false) {
  const color = directionColor(asset.direction);
  const content = `<div class="gauge" style="--value:${asset.score};--gauge-color:${color}"><span>${asset.score}%</span></div>${withoutWrap ? '' : `<b>${asset.symbol}</b><span style="color:${color};font-size:10px;font-weight:700;display:block;margin-top:2px;">${asset.direction}</span>`}`;
  return withoutWrap ? content : `<div class="gauge-wrap">${content}</div>`;
}

function renderAssets() {
  const visible = appState.assets.filter(asset => asset.group === activeAssetGroup);
  $('#assetToggles').innerHTML = visible.map(asset => `<div class="asset-toggle"><span>${asset.symbol}</span><button class="switch ${asset.enabled ? 'on' : ''}" data-toggle-asset="${asset.symbol}" data-enabled="${asset.enabled}" aria-label="Toggle ${asset.symbol}"></button></div>`).join('');
}

function renderPriorities() {
  const colors = { PRIORITY_1: '#18ee77', PRIORITY_2: '#f5b51b', PRIORITY_3: '#ff4c56' };
  const labels = { PRIORITY_1: 'PRIORITY_1 (High)', PRIORITY_2: 'PRIORITY_2 (Medium)', PRIORITY_3: 'PRIORITY_3 (Low)' };
  $('#priorityGrid').innerHTML = Object.keys(labels).map(key => {
    const value = Number(appState.settings.priority_confidence[key]);
    const items = (appState.priorities[key] || []).map(asset => `<div class="priority-item"><span>${asset.symbol}</span><span>${asset.score}%</span></div>`).join('');
    return `<div class="priority-column" style="--priority-color:${colors[key]}"><h4>${labels[key]}</h4><div class="priority-items">${items}</div><div class="priority-control"><label><span>CONFIDENCE</span><b data-priority-output="${key}">${value}%</b></label><input type="range" min="0" max="100" value="${value}" data-priority-range="${key}"></div></div>`;
  }).join('');
}

function renderBrains() {
  const ekg = `<svg class="ekg-line" viewBox="0 0 100 30"><polyline points="0,15 20,15 30,5 40,25 50,15 100,15" /></svg>`;
  $('#brainGrid').innerHTML = appState.brains.map((brain, idx) => `<div class="brain-card" style="--brain-color:${brainColors[idx]}"><small>${String(brain.id).padStart(2, '0')}</small><div class="cyber-orb"><img src="/assets/${idx + 1}.jpg" />${ekg}</div><span>${brain.name.replace(' ', '<br>')}</span></div>`).join('');
}

function renderBrainPage() {
  const ekg = `<svg class="ekg-line" viewBox="0 0 100 30"><polyline points="0,15 20,15 30,5 40,25 50,15 100,15" /></svg>`;
  $('#brainPageGrid').innerHTML = appState.brains.map((brain, idx) => `<article class="brain-page-card" style="--brain-color:${brainColors[idx]}"><header><strong>${String(brain.id).padStart(2, '0')} ${brain.name}</strong><span class="positive">ONLINE</span></header><div class="cyber-orb large"><img src="/assets/${idx + 1}.jpg" />${ekg}</div><div class="score-line"><span>Engine confidence</span><b>${brain.score}%</b></div><div class="score-track"><i style="width:${brain.score}%"></i></div></article>`).join('');
}

function renderMarketsPage() {
  $('#marketCards').innerHTML = appState.assets.map(asset => `<article class="market-card"><header><h3>${asset.symbol}</h3><button class="switch ${asset.enabled ? 'on' : ''}" data-toggle-asset="${asset.symbol}" data-enabled="${asset.enabled}"></button></header><div class="price">${fmtPrice(asset.price, asset.symbol)}</div><footer><span>${asset.group}</span><b class="${asset.direction === 'BUY' ? 'direction-buy' : 'direction-sell'}">${asset.direction} ${asset.score}%</b></footer></article>`).join('');
}

function renderRiskControls() {
  const settings = appState.settings;
  const balance = Number(appState.account?.balance || 25000);
  $('#autotradeToggle').checked = Boolean(settings.autotrade);

  // ——— Update Input Sliders & Fields (if not dragging) ———
  if (!window.isSliderDragging && (!document.activeElement || (!document.activeElement.matches('input[type="range"]') && !document.activeElement.matches('input[type="number"]')))) {
    $('#tpTargetRange').value = settings.tp_target_usd !== undefined ? settings.tp_target_usd : 30;
    $('#tpTargetOutput').textContent = `${$('#tpTargetRange').value} USD`;
    
    if ($('#slTargetRange')) {
      $('#slTargetRange').value = settings.sl_target_usd !== undefined ? settings.sl_target_usd : 30;
      $('#slTargetOutput').textContent = `${$('#slTargetRange').value} USD`;
    }
    if ($('#dailyLossRange')) {
      $('#dailyLossRange').value = settings.daily_loss_limit_usd !== undefined ? settings.daily_loss_limit_usd : 50;
      $('#dailyLossOutput').textContent = `${$('#dailyLossRange').value} USD`;
    }
    if ($('#dynamicLotToggle')) {
      const isDyn = settings.use_dynamic_lot !== undefined ? Boolean(settings.use_dynamic_lot) : true;
      $('#dynamicLotToggle').checked = isDyn;
      $('#dynamicLotStatus').textContent = isDyn ? 'ON' : 'OFF';
      $('#dynamicLotStatus').style.color = isDyn ? '#20a9ff' : '#ff4c56';
    }

    $('#maxOrdersRange').value = settings.max_positions !== undefined ? settings.max_positions : 3;
    $('#maxOrdersOutput').textContent = `${settings.max_positions !== undefined ? settings.max_positions : 3} ORDERS`;
    $('#cooldownRange').value = settings.cooldown_seconds !== undefined ? settings.cooldown_seconds : 60;
    $('#cooldownOutput').textContent = `${settings.cooldown_seconds !== undefined ? settings.cooldown_seconds : 60} SEC`;
    $('#riskRange').value = settings.risk_percent !== undefined ? settings.risk_percent : 0.5;
    $('#riskOutput').textContent = `${Number($('#riskRange').value).toFixed(1)}%`;
    $('#lotInput').value = Number(settings.default_lot || 0.02).toFixed(2);
    $('#modalLot').value = Number(settings.default_lot || 0.02).toFixed(2);
  }

  // ——— Read Current Sheet Values ———
  const tpTargetUsd = Number($('#tpTargetRange').value || settings.tp_target_usd || 30);
  const slTargetUsd = Number($('#slTargetRange')?.value || settings.sl_target_usd || 30);
  const dailyLossUsd = Number($('#dailyLossRange')?.value || settings.daily_loss_limit_usd || 50);
  const riskPct = Number($('#riskRange').value || settings.risk_percent || 0.5);
  const defaultLot = Number($('#lotInput').value || settings.default_lot || 0.02);
  const maxOrders = Number($('#maxOrdersRange').value || settings.max_positions || 3);
  const cooldownSec = Number($('#cooldownRange').value || settings.cooldown_seconds || 60);

  const riskPerTradeUsd = (balance * riskPct) / 100;
  const tpTargetPct = (tpTargetUsd / Math.max(1, balance)) * 100;
  const slTargetPct = (slTargetUsd / Math.max(1, balance)) * 100;
  const maxExposureUsd = riskPerTradeUsd * maxOrders;
  const maxExposurePct = riskPct * maxOrders;

  // ——— Update Summary Metric Cards ———
  if ($('#sheetBalance')) $('#sheetBalance').textContent = fmtMoney(balance);
  if ($('#sheetRiskPerTradeUsd')) $('#sheetRiskPerTradeUsd').textContent = fmtMoney(riskPerTradeUsd);
  if ($('#sheetProfitTarget')) $('#sheetProfitTarget').textContent = fmtMoney(tpTargetUsd);
  if ($('#sheetProfitTargetPct')) $('#sheetProfitTargetPct').textContent = `+${tpTargetPct.toFixed(2)}%`;
  if ($('#sheetDefaultLot')) $('#sheetDefaultLot').textContent = `${defaultLot.toFixed(2)} Lot`;
  if ($('#sheetMaxExposure')) $('#sheetMaxExposure').textContent = fmtMoney(maxExposureUsd);
  if ($('#sheetMaxExposurePct')) $('#sheetMaxExposurePct').textContent = `${maxExposurePct.toFixed(1)}%`;
  if ($('#sheetCooldownText')) $('#sheetCooldownText').textContent = `${cooldownSec} SEC`;

  // ——— Update Table Sheet Calculation Columns ———
  if ($('#sheetTpTargetCalc')) $('#sheetTpTargetCalc').textContent = `+${tpTargetPct.toFixed(2)}% ของ Balance (${fmtMoney(balance)})`;
  if ($('#sheetSlTargetCalc')) $('#sheetSlTargetCalc').textContent = `ตัดขาดทุนเมื่อติดลบ -$${slTargetUsd.toFixed(2)} (-${slTargetPct.toFixed(2)}%)`;
  if ($('#sheetDailyLossCalc')) $('#sheetDailyLossCalc').textContent = `จำกัดขาดทุนสูงสุด $${dailyLossUsd.toFixed(2)} / วัน`;
  if ($('#sheetRiskCalc')) $('#sheetRiskCalc').textContent = `${fmtMoney(riskPerTradeUsd)} ต่อออเดอร์`;
  if ($('#sheetLotCalc')) $('#sheetLotCalc').textContent = `Exposure ~$${(defaultLot * 100).toFixed(2)} / 10 Pips`;
  if ($('#sheetMaxOrdersCalc')) $('#sheetMaxOrdersCalc').textContent = `Max Exposure ${fmtMoney(maxExposureUsd)} (${maxExposurePct.toFixed(1)}%)`;
  if ($('#sheetCooldownCalc')) $('#sheetCooldownCalc').textContent = `พักระบบ ${cooldownSec} วินาทีก่อนออกไม้ถัดไป`;

  // ——— Render Matrix Sub-tables ———
  renderPriorityMatrixTable(settings, defaultLot, riskPerTradeUsd);
  renderProfitProjectionTable(balance, tpTargetUsd, riskPerTradeUsd);
  renderAssetSizingTable(balance, riskPerTradeUsd);
}

function renderPriorityMatrixTable(settings, defaultLot, riskPerTradeUsd) {
  const container = $('#riskPriorityTableBody');
  if (!container) return;
  const pri = settings.priority_confidence || { PRIORITY_1: 85, PRIORITY_2: 65, PRIORITY_3: 62 };

  const tiers = [
    { key: 'PRIORITY_1', label: 'PRIORITY 1 (High Conf.)', minScore: pri.PRIORITY_1 || 85, mult: 1.0, badge: 'tag-green', strat: '⚡ Aggressive Entry & Full TP Target' },
    { key: 'PRIORITY_2', label: 'PRIORITY 2 (Medium Conf.)', minScore: pri.PRIORITY_2 || 65, mult: 0.7, badge: 'tag-gold', strat: '⚖️ Standard Entry & Trailing Stop' },
    { key: 'PRIORITY_3', label: 'PRIORITY 3 (Low Conf.)', minScore: pri.PRIORITY_3 || 62, mult: 0.5, badge: 'tag-orange', strat: '🛡️ Conservative Sizing & Tight SL' },
  ];

  container.innerHTML = tiers.map(tier => {
    const estLot = Math.max(0.01, defaultLot * tier.mult).toFixed(2);
    const estRiskUsd = fmtMoney(riskPerTradeUsd * tier.mult);
    return `
      <tr>
        <td><strong>${tier.label}</strong></td>
        <td>
          <div style="display:flex;align-items:center;gap:8px;">
            <input type="range" min="50" max="95" value="${tier.minScore}" data-risk-priority="${tier.key}" style="accent-color:#00d9ff;width:90px;">
            <output data-risk-priority-output="${tier.key}" class="sheet-calc-val">${tier.minScore}%</output>
          </div>
        </td>
        <td><span class="sheet-calc-val">${tier.mult.toFixed(1)}x Lot</span></td>
        <td><b style="color:#fff;">${estLot} Lot</b></td>
        <td><b style="color:var(--cyan);">${estRiskUsd}</b></td>
        <td><span class="tag ${tier.badge}">${tier.strat}</span></td>
      </tr>
    `;
  }).join('');
}

function renderProfitProjectionTable(balance, tpTargetUsd, riskPerTradeUsd) {
  const container = $('#profitProjectionBody');
  if (!container) return;

  const targets = [
    { name: '🎯 Daily Close All Target', profitUsd: tpTargetUsd, rule: 'Auto Close-All when triggered', rr: '1 : 2.0' },
    { name: '🌱 +5.0% Capital Growth', profitUsd: balance * 0.05, rule: 'Milestone 1 — Secure Partial Profit', rr: '1 : 2.5' },
    { name: '🚀 +10.0% Capital Growth', profitUsd: balance * 0.10, rule: 'Milestone 2 — Move SL to Breakeven', rr: '1 : 3.0' },
    { name: '🏆 +20.0% Capital Growth', profitUsd: balance * 0.20, rule: 'Milestone 3 — Compound Capital Target', rr: '1 : 4.0' },
  ];

  container.innerHTML = targets.map(t => {
    const targetEquity = balance + t.profitUsd;
    const requiredWins = Math.ceil(t.profitUsd / Math.max(1, riskPerTradeUsd * 2));
    return `
      <tr>
        <td><strong>${t.name}</strong></td>
        <td><b style="color:var(--green);">${fmtMoney(t.profitUsd)}</b></td>
        <td><b style="color:#fff;">${fmtMoney(targetEquity)}</b></td>
        <td><span class="sheet-calc-val">~${requiredWins} Trades</span></td>
        <td><span class="tag tag-green">${t.rule}</span></td>
        <td><small style="color:var(--gold);font-weight:700;">${t.rr}</small></td>
      </tr>
    `;
  }).join('');
}

function renderAssetSizingTable(balance, riskPerTradeUsd) {
  const container = $('#assetSizingBody');
  if (!container) return;

  const assets = [
    { group: 'FOREX', symbols: 'EURUSD, GBPUSD, USDJPY, AUDUSD...', slPips: 15, maxPos: 5, riskLevel: 'tag-green', text: 'Low Volatility' },
    { group: 'GOLD', symbols: 'XAUUSD, XAGUSD', slPips: 85, maxPos: 2, riskLevel: 'tag-gold', text: 'Medium Volatility' },
    { group: 'CRYPTO', symbols: 'BTCUSD, ETHUSD', slPips: 250, maxPos: 1, riskLevel: 'tag-purple', text: 'High Volatility' },
    { group: 'OIL', symbols: 'UKOIL, USOIL', slPips: 50, maxPos: 1, riskLevel: 'tag-orange', text: 'Medium-High' },
  ];

  container.innerHTML = assets.map(a => {
    // Formula: Lot = Risk USD / (SL Pips * Pip Value per Lot)
    const pipValuePerLot = a.group === 'GOLD' ? 10 : a.group === 'CRYPTO' ? 1 : 10;
    const calcLot = Math.max(0.01, riskPerTradeUsd / (a.slPips * pipValuePerLot)).toFixed(2);
    return `
      <tr>
        <td><strong>${a.group}</strong></td>
        <td><small style="color:var(--muted);">${a.symbols}</small></td>
        <td><span class="sheet-calc-val">~${a.slPips} Pips</span></td>
        <td><b style="color:var(--cyan);">${calcLot} Lot</b></td>
        <td><b style="color:#fff;">Max ${a.maxPos} Orders</b></td>
        <td><span class="tag ${a.riskLevel}">${a.text}</span></td>
      </tr>
    `;
  }).join('');
}

function applyRiskPreset(name) {
  const presets = {
    conservative: { tp_target_usd: 30, risk_percent: 0.5, default_lot: 0.05, max_positions: 3, cooldown_seconds: 15, priority_confidence: { PRIORITY_1: 85, PRIORITY_2: 70, PRIORITY_3: 65 } },
    moderate: { tp_target_usd: 50, risk_percent: 1.0, default_lot: 0.10, max_positions: 5, cooldown_seconds: 5, priority_confidence: { PRIORITY_1: 85, PRIORITY_2: 65, PRIORITY_3: 62 } },
    aggressive: { tp_target_usd: 100, risk_percent: 2.0, default_lot: 0.20, max_positions: 8, cooldown_seconds: 0, priority_confidence: { PRIORITY_1: 80, PRIORITY_2: 60, PRIORITY_3: 55 } },
    scalper: { tp_target_usd: 25, risk_percent: 1.5, default_lot: 0.15, max_positions: 10, cooldown_seconds: 3, priority_confidence: { PRIORITY_1: 75, PRIORITY_2: 60, PRIORITY_3: 55 } },
  };

  const selected = presets[name];
  if (!selected) return;

  $('#tpTargetRange').value = selected.tp_target_usd;
  $('#tpTargetOutput').textContent = `${selected.tp_target_usd} USD`;
  $('#riskRange').value = selected.risk_percent;
  $('#riskOutput').textContent = `${selected.risk_percent.toFixed(1)}%`;
  $('#lotInput').value = selected.default_lot.toFixed(2);
  $('#maxOrdersRange').value = selected.max_positions;
  $('#maxOrdersOutput').textContent = `${selected.max_positions} ORDERS`;
  $('#cooldownRange').value = selected.cooldown_seconds;
  $('#cooldownOutput').textContent = `${selected.cooldown_seconds} SEC`;

  $$('.preset-btn').forEach(btn => btn.classList.toggle('active', btn.dataset.preset === name));
  saveRiskSettings();
  toast('ปรับ Preset สำเร็จ', `โหลดการตั้งค่า ${name.toUpperCase()} แล้ว`);
}

function exportRiskSheetCSV() {
  if (!appState) return;
  const settings = appState.settings;
  const balance = Number(appState.account?.balance || 25000);
  const tpTargetUsd = Number($('#tpTargetRange').value || settings.tp_target_usd);
  const riskPct = Number($('#riskRange').value || settings.risk_percent);
  const defaultLot = Number($('#lotInput').value || settings.default_lot);
  const maxOrders = Number($('#maxOrdersRange').value || settings.max_positions || 5);
  const cooldownSec = Number($('#cooldownRange').value || settings.cooldown_seconds || 5);
  const riskPerTradeUsd = (balance * riskPct) / 100;

  let csvContent = "\uFEFF"; // UTF-8 BOM
  csvContent += "NEXORA AI 16 BRAINS — RISK CONTROL & PROFIT TARGET SHEET\n";
  csvContent += `Generated Date,${new Date().toLocaleString('th-TH')}\n`;
  csvContent += `Account Balance,$${balance.toFixed(2)}\n\n`;

  csvContent += "PARAMETER,SETTING VALUE,CALCULATED METRIC,IMPACT RULE\n";
  csvContent += `CLOSE ALL TOTAL PROFIT $,$${tpTargetUsd.toFixed(2)},+${((tpTargetUsd / balance) * 100).toFixed(2)}% of Balance,Auto Close All Positions\n`;
  csvContent += `TRADE RISK (%),${riskPct.toFixed(1)}%,$${riskPerTradeUsd.toFixed(2)} per order,Trade Risk Sizing\n`;
  csvContent += `DEFAULT LOT SIZE,${defaultLot.toFixed(2)} Lot,Exposure ~$${(defaultLot * 100).toFixed(2)} / 10 Pips,Base Lot Allocation\n`;
  csvContent += `MAX OPEN ORDERS,${maxOrders} Orders,$${(riskPerTradeUsd * maxOrders).toFixed(2)} Max Exposure,Over-trading Guard\n`;
  csvContent += `POST-CLOSE COOLDOWN,${cooldownSec} Sec,Pause ${cooldownSec}s after close-all,Safety Cooldown\n\n`;

  csvContent += "PRIORITY CONFIDENCE MATRIX\n";
  csvContent += "Tier,Min Confidence (%),Lot Multiplier,Estimated Lot,Risk Per Trade ($)\n";
  const pri = settings.priority_confidence || {};
  csvContent += `PRIORITY 1,${pri.PRIORITY_1 || 85}%,1.0x,${(defaultLot * 1.0).toFixed(2)} Lot,$${(riskPerTradeUsd * 1.0).toFixed(2)}\n`;
  csvContent += `PRIORITY 2,${pri.PRIORITY_2 || 65}%,0.7x,${(defaultLot * 0.7).toFixed(2)} Lot,$${(riskPerTradeUsd * 0.7).toFixed(2)}\n`;
  csvContent += `PRIORITY 3,${pri.PRIORITY_3 || 62}%,0.5x,${(defaultLot * 0.5).toFixed(2)} Lot,$${(riskPerTradeUsd * 0.5).toFixed(2)}\n\n`;

  csvContent += "PROFIT PROJECTION MATRIX\n";
  csvContent += "Milestone,Target Profit ($),Target Equity ($),Auto Close Rule\n";
  csvContent += `Daily Target,$${tpTargetUsd.toFixed(2)},$${(balance + tpTargetUsd).toFixed(2)},Auto Close-All when triggered\n`;
  csvContent += `+5% Capital Growth,$${(balance * 0.05).toFixed(2)},$${(balance * 1.05).toFixed(2)},Milestone 1 — Secure Profit\n`;
  csvContent += `+10% Capital Growth,$${(balance * 0.10).toFixed(2)},$${(balance * 1.10).toFixed(2)},Milestone 2 — Move SL to Breakeven\n`;
  csvContent += `+20% Capital Growth,$${(balance * 0.20).toFixed(2)},$${(balance * 1.20).toFixed(2)},Milestone 3 — Capital Compound\n`;

  const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.setAttribute("download", `NEXORA_Risk_Control_Sheet_${new Date().toISOString().slice(0, 10)}.csv`);
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  toast('ส่งออกไฟล์เรียบร้อย', 'ดาวน์โหลดตาราง Risk Control Sheet (.csv) แล้ว');
}

function renderTelegramSettings() {
  const config = appState.settings.telegram;
  $('#telegramEnabled').checked = Boolean(config.enabled);
  if (!$('#telegramChatId').value) $('#telegramChatId').value = config.chat_id || '';
  $('#telegramToken').placeholder = config.token_set ? 'Saved token ••••••••' : '123456789:AA...';
}

function renderAnalytics() {
  const avgScore = appState.assets.reduce((sum, a) => sum + a.score, 0) / appState.assets.length;
  pushHistory('win', 70 + avgScore / 15 + (Math.random() - .5));
  pushHistory('factor', 1.8 + avgScore / 220 + (Math.random() - .5) * .05);
  pushHistory('confidence', avgScore);
  pushHistory('drawdown', Math.max(1, 7 - avgScore / 18 + (Math.random() - .5) * .15));
  $('#performanceBars').innerHTML = appState.brains.map(brain => `<div class="performance-row"><span>${brain.id.toString().padStart(2, '0')} — ${brain.name}</span><span class="performance-track"><i style="width:${brain.score}%"></i></span><b>${brain.score}%</b></div>`).join('');
}

function drawAnalyticsSparklines() {
  drawSparkline($('#sparkWin'), sparkHistory.win, '#20a9ff');
  drawSparkline($('#sparkFactor'), sparkHistory.factor, '#18ee77');
  drawSparkline($('#sparkConfidence'), sparkHistory.confidence, '#f5b51b');
  drawSparkline($('#sparkDrawdown'), sparkHistory.drawdown, '#ff3d48');
}

function updateChartLabels() {
  if (!chartData || !chartData.candles.length) return;
  const last = chartData.candles.at(-1);
  const previous = chartData.candles.at(-2) || last;
  const change = Number(last.close) - Number(previous.close);
  const pct = change / Number(previous.close) * 100;
  $('#ohlcText').textContent = `O ${fmtPrice(last.open)}  H ${fmtPrice(last.high)}  L ${fmtPrice(last.low)}  C ${fmtPrice(last.close)}  ${change >= 0 ? '+' : ''}${fmtPrice(change)} (${pct >= 0 ? '+' : ''}${pct.toFixed(2)}%)`;
  $('#chartPrice').textContent = fmtPrice(last.close);
  $('#chartChange').textContent = `${pct >= 0 ? '+' : ''}${pct.toFixed(2)}%`;
  $('#chartChange').className = pct >= 0 ? 'positive' : 'negative';
  $('#atrValue').textContent = fmtPrice(chartData.atr);
  const currentAsset = appState?.assets.find(asset => asset.symbol === selectedSymbol);
  const artScore = currentAsset?.score || 72;
  $('#artScore').textContent = artScore;
  $('#trendStrength').textContent = `${artScore}%`;
  $('#trendProgress').style.width = `${artScore}%`;
  $('#marketRegime').textContent = artScore >= 70 ? 'TRENDING' : 'RANGING';
  const atrPips = Math.round(Math.abs(Number(chartData.atr)) * (selectedSymbol.endsWith('JPY') ? 100 : selectedSymbol.includes('USD') && Number(last.close) < 10 ? 10000 : 10));
  $('#recommendedSl').textContent = `${Math.max(1, atrPips)} Pips`;
  $('#recommendedTp').textContent = `${Math.max(2, atrPips * 2)} Pips`;
  $('#modalPricePreview').textContent = `${selectedSymbol} ${fmtPrice(last.close)}`;
}

function setupCanvas(canvas, cssWidth, cssHeight) {
  const ratio = Math.max(1, window.devicePixelRatio || 1);
  const rect = canvas.getBoundingClientRect();
  const width = Math.max(10, cssWidth || rect.width);
  const height = Math.max(10, cssHeight || rect.height);
  canvas.width = Math.floor(width * ratio);
  canvas.height = Math.floor(height * ratio);
  const ctx = canvas.getContext('2d');
  ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
  ctx.clearRect(0, 0, width, height);
  return { ctx, width, height };
}

function drawTradingChart(canvas, data) {
  if (!canvas || !data?.candles?.length) return;
  const { ctx, width, height } = setupCanvas(canvas);
  const padLeft = 12, padRight = 60, padTop = 11, padBottom = 17;
  const priceTop = padTop, priceHeight = height * .53;
  const volumeTop = priceTop + priceHeight, volumeHeight = height * .10;
  const rsiTop = volumeTop + volumeHeight + 8, rsiHeight = height * .13;
  const macdTop = rsiTop + rsiHeight + 8, macdHeight = height - macdTop - padBottom;
  const chartWidth = width - padLeft - padRight;
  const candles = data.candles;
  const allPrices = candles.flatMap(c => [Number(c.high), Number(c.low)]).concat([Number(data.tp), Number(data.sl)]);
  const minPrice = Math.min(...allPrices), maxPrice = Math.max(...allPrices);
  const range = Math.max(1e-9, maxPrice - minPrice);
  const x = i => padLeft + (i + .5) * chartWidth / candles.length;
  const yPrice = value => priceTop + (maxPrice - value) / range * priceHeight;

  ctx.fillStyle = '#03101d'; ctx.fillRect(0, 0, width, height);
  ctx.strokeStyle = 'rgba(111,155,182,.12)'; ctx.lineWidth = 1;
  for (let i = 0; i <= 6; i++) { const yy = priceTop + i * priceHeight / 6; ctx.beginPath(); ctx.moveTo(padLeft, yy); ctx.lineTo(width - padRight, yy); ctx.stroke(); }
  for (let i = 0; i <= 8; i++) { const xx = padLeft + i * chartWidth / 8; ctx.beginPath(); ctx.moveTo(xx, priceTop); ctx.lineTo(xx, height - padBottom); ctx.stroke(); }

  const candleWidth = Math.max(2, Math.min(7, chartWidth / candles.length * .68));
  candles.forEach((candle, i) => {
    const open = Number(candle.open), close = Number(candle.close), high = Number(candle.high), low = Number(candle.low);
    const up = close >= open; const color = up ? '#18de76' : '#ff3d48';
    ctx.strokeStyle = color; ctx.fillStyle = color; ctx.lineWidth = 1;
    ctx.beginPath(); ctx.moveTo(x(i), yPrice(high)); ctx.lineTo(x(i), yPrice(low)); ctx.stroke();
    const top = Math.min(yPrice(open), yPrice(close)); const bodyH = Math.max(1, Math.abs(yPrice(close) - yPrice(open)));
    ctx.fillRect(x(i) - candleWidth / 2, top, candleWidth, bodyH);
  });

  drawSeries(ctx, data.ema20, x, yPrice, '#f3b319', 1.4);
  drawSeries(ctx, data.ema50, x, yPrice, '#159dff', 1.4);
  drawSeries(ctx, data.ema200, x, yPrice, '#9a52f4', 1.4);

  drawHorizontalLabel(ctx, data.tp, 'TP', '#18ee77', yPrice, padLeft, width - padRight);
  drawHorizontalLabel(ctx, data.sl, 'SL', '#ff3d48', yPrice, padLeft, width - padRight);

  const markerPoints = [Math.floor(candles.length * .38), Math.floor(candles.length * .62), Math.floor(candles.length * .86)];
  markerPoints.forEach((idx, n) => {
    const buy = n !== 0;
    const c = candles[idx];
    drawMarker(ctx, x(idx), buy ? yPrice(Number(c.low)) + 14 : yPrice(Number(c.high)) - 18, buy ? 'BUY' : 'SELL', buy ? '#18ee77' : '#ff3d48');
  });

  ctx.fillStyle = '#86a0b1'; ctx.font = '9px sans-serif'; ctx.textAlign = 'left';
  for (let i = 0; i <= 6; i++) { const value = maxPrice - i * range / 6; ctx.fillText(fmtPrice(value), width - padRight + 5, priceTop + i * priceHeight / 6 + 3); }

  const maxVol = Math.max(...candles.map(c => Number(c.volume)), 1);
  candles.forEach((c, i) => { ctx.fillStyle = Number(c.close) >= Number(c.open) ? 'rgba(24,222,118,.43)' : 'rgba(255,61,72,.42)'; const h = Number(c.volume) / maxVol * (volumeHeight - 3); ctx.fillRect(x(i) - candleWidth / 2, volumeTop + volumeHeight - h, candleWidth, h); });
  ctx.fillStyle = '#50d9a0'; ctx.font = '8px sans-serif'; ctx.fillText(`Volume ${Math.round(Number(candles.at(-1).volume) / 100) / 10}K`, padLeft + 3, volumeTop + 10);

  ctx.strokeStyle = 'rgba(111,155,182,.16)'; ctx.beginPath(); ctx.moveTo(padLeft, rsiTop); ctx.lineTo(width - padRight, rsiTop); ctx.stroke();
  const yRsi = v => rsiTop + (100 - v) / 100 * rsiHeight;
  [30, 70].forEach(level => { ctx.setLineDash([4, 4]); ctx.strokeStyle = 'rgba(180,195,205,.22)'; ctx.beginPath(); ctx.moveTo(padLeft, yRsi(level)); ctx.lineTo(width - padRight, yRsi(level)); ctx.stroke(); ctx.setLineDash([]); });
  drawSeries(ctx, data.rsi, x, yRsi, '#b56bff', 1.2);
  ctx.fillStyle = '#a77aff'; ctx.fillText(`RSI(14) ${Number(data.rsi.at(-1)).toFixed(2)}`, padLeft + 3, rsiTop + 10);

  const macdValues = [...data.macd, ...data.macd_signal, ...data.macd_hist];
  const macdMax = Math.max(...macdValues.map(Math.abs), 1e-8);
  const yMacd = v => macdTop + macdHeight / 2 - (v / macdMax) * (macdHeight * .42);
  ctx.strokeStyle = 'rgba(111,155,182,.18)'; ctx.beginPath(); ctx.moveTo(padLeft, yMacd(0)); ctx.lineTo(width - padRight, yMacd(0)); ctx.stroke();
  data.macd_hist.forEach((value, i) => { ctx.fillStyle = value >= 0 ? 'rgba(0,225,194,.65)' : 'rgba(255,61,72,.7)'; const yy = yMacd(value), zero = yMacd(0); ctx.fillRect(x(i) - candleWidth / 2, Math.min(yy, zero), candleWidth, Math.max(1, Math.abs(zero - yy))); });
  drawSeries(ctx, data.macd, x, yMacd, '#1d9eff', 1.1); drawSeries(ctx, data.macd_signal, x, yMacd, '#ff8b22', 1.1);
  ctx.fillStyle = '#8cb4c9'; ctx.fillText(`MACD(12,26,9)`, padLeft + 3, macdTop + 10);

  ctx.textAlign = 'center'; ctx.fillStyle = '#748e9f'; ctx.font = '8px sans-serif';
  for (let i = 0; i < 6; i++) { const idx = Math.floor(i * (candles.length - 1) / 5); const d = new Date(Number(candles[idx].time) * 1000); ctx.fillText(d.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' }), x(idx), height - 4); }
}

function drawSeries(ctx, values, xFn, yFn, color, lineWidth = 1) {
  if (!values?.length) return;
  ctx.strokeStyle = color; ctx.lineWidth = lineWidth; ctx.beginPath();
  values.forEach((value, i) => { const xx = xFn(i), yy = yFn(Number(value)); if (i === 0) ctx.moveTo(xx, yy); else ctx.lineTo(xx, yy); });
  ctx.stroke();
}

function drawHorizontalLabel(ctx, value, label, color, yFn, left, right) {
  const yy = yFn(Number(value)); ctx.save(); ctx.setLineDash([6, 4]); ctx.strokeStyle = color; ctx.globalAlpha = .8; ctx.beginPath(); ctx.moveTo(left + 220, yy); ctx.lineTo(right, yy); ctx.stroke(); ctx.restore();
  ctx.fillStyle = color; ctx.fillRect(right - 24, yy - 8, 23, 16); ctx.fillStyle = '#07121d'; ctx.font = 'bold 9px sans-serif'; ctx.textAlign = 'center'; ctx.fillText(label, right - 12, yy + 3);
}

function drawMarker(ctx, xx, yy, label, color) {
  ctx.fillStyle = color; ctx.strokeStyle = '#07121d'; ctx.lineWidth = 1; const w = label.length * 6 + 8; ctx.fillRect(xx - w / 2, yy - 8, w, 16); ctx.strokeRect(xx - w / 2, yy - 8, w, 16); ctx.fillStyle = '#fff'; ctx.font = 'bold 8px sans-serif'; ctx.textAlign = 'center'; ctx.fillText(label, xx, yy + 3);
}

function drawMiniChart(canvas, data) {
  if (!canvas || !data?.candles?.length) return;
  const { ctx, width, height } = setupCanvas(canvas);
  ctx.fillStyle = '#03101d'; ctx.fillRect(0, 0, width, height);
  const candles = data.candles.slice(-45);
  const min = Math.min(...candles.map(c => Number(c.low))), max = Math.max(...candles.map(c => Number(c.high)));
  const range = Math.max(1e-9, max - min); const x = i => 5 + (i + .5) * (width - 10) / candles.length; const y = v => 6 + (max - v) / range * (height - 16);
  ctx.strokeStyle = 'rgba(89,139,170,.13)';
  for (let i = 0; i < 5; i++) { const yy = 7 + i * (height - 14) / 4; ctx.beginPath(); ctx.moveTo(4, yy); ctx.lineTo(width - 4, yy); ctx.stroke(); }
  const w = Math.max(2, (width - 10) / candles.length * .65);
  candles.forEach((c, i) => { const color = Number(c.close) >= Number(c.open) ? '#18de76' : '#ff3d48'; ctx.strokeStyle = color; ctx.fillStyle = color; ctx.beginPath(); ctx.moveTo(x(i), y(Number(c.high))); ctx.lineTo(x(i), y(Number(c.low))); ctx.stroke(); ctx.fillRect(x(i) - w / 2, Math.min(y(Number(c.open)), y(Number(c.close))), w, Math.max(1, Math.abs(y(Number(c.open)) - y(Number(c.close))))); });
  const offset = data.candles.length - candles.length;
  drawSeries(ctx, data.ema20.slice(offset), x, y, '#f5b51b', 1);
  drawSeries(ctx, data.ema50.slice(offset), x, y, '#1a9eff', 1);
  drawSeries(ctx, data.ema200.slice(offset), x, y, '#9b5be9', 1);
}

function drawSparkline(canvas, values, color) {
  if (!canvas || values.length < 2) return;
  const { ctx, width, height } = setupCanvas(canvas);
  const min = Math.min(...values), max = Math.max(...values), range = Math.max(1e-9, max - min);
  ctx.strokeStyle = color; ctx.lineWidth = 1.4; ctx.shadowColor = color; ctx.shadowBlur = 6; ctx.beginPath();
  values.forEach((value, i) => { const xx = i / (values.length - 1) * width; const yy = height - 3 - (value - min) / range * (height - 7); if (i === 0) ctx.moveTo(xx, yy); else ctx.lineTo(xx, yy); }); ctx.stroke(); ctx.shadowBlur = 0;
}

function openTradeModal(action) {
  currentTradeAction = action;
  const modal = $('#tradeModal');
  const title = $('#tradeModalTitle');
  const submit = $('#tradeModalSubmit');
  $('#modalSymbol').value = selectedSymbol;
  const pending = action === 'PENDING';
  $('#pendingFields').classList.toggle('hidden', !pending);
  title.textContent = pending ? 'PENDING ORDER' : `${action} ORDER`;
  submit.textContent = pending ? 'CREATE PENDING ORDER' : `CONFIRM ${action}`;
  submit.className = `modal-submit ${action === 'SELL' ? 'sell' : 'buy'}`;
  modal.classList.add('open');
  modal.setAttribute('aria-hidden', 'false');
}

function closeTradeModal() {
  $('#tradeModal').classList.remove('open');
  $('#tradeModal').setAttribute('aria-hidden', 'true');
}

async function submitTrade() {
  const symbol = $('#modalSymbol').value;
  const lot = Number($('#modalLot').value);
  try {
    let result;
    if (currentTradeAction === 'PENDING') {
      result = await api('/trade/pending', { method: 'POST', body: JSON.stringify({ symbol, lot, order_type: $('#pendingType').value, price: $('#pendingPrice').value || null }) });
      toast('สร้าง Pending Order แล้ว', `Ticket #${result.ticket || result.order || '-'}`);
    } else {
      result = await api('/trade/market', { method: 'POST', body: JSON.stringify({ symbol, lot, direction: currentTradeAction }) });
      toast(`${currentTradeAction} สำเร็จ`, `${symbol} Lot ${lot.toFixed(2)}`);
    }
    closeTradeModal(); await refreshState();
  } catch (error) { toast('ส่งคำสั่งไม่สำเร็จ', error.message, 'error'); }
}

async function closePosition(ticket) {
  try { await api('/trade/close', { method: 'POST', body: JSON.stringify({ ticket }) }); toast('ปิดออเดอร์แล้ว', `Ticket #${ticket}`); selectedPositionTicket = null; await refreshState(); }
  catch (error) { toast('ปิดออเดอร์ไม่สำเร็จ', error.message, 'error'); }
}

async function closeAllPositions() {
  if (!confirm('ยืนยันปิด Open Positions ทั้งหมด?')) return;
  try { const result = await api('/trade/close-all', { method: 'POST', body: '{}' }); toast('Close All สำเร็จ', `Realized P/L ${Number(result.realized || 0).toFixed(2)} USD`); selectedPositionTicket = null; await refreshState(); }
  catch (error) { toast('Close All ไม่สำเร็จ', error.message, 'error'); }
}

async function toggleAsset(symbol, enabled) {
  try { await api('/assets/toggle', { method: 'POST', body: JSON.stringify({ symbol, enabled }) }); await refreshState(); }
  catch (error) { toast('เปลี่ยนสถานะสินทรัพย์ไม่สำเร็จ', error.message, 'error'); }
}

async function savePriorityRanges() {
  const values = {};
  $$('[data-priority-range]').forEach(range => values[range.dataset.priorityRange] = Number(range.value));
  try { await api('/settings', { method: 'POST', body: JSON.stringify({ priority_confidence: values }) }); toast('บันทึก Confidence แล้ว'); await refreshState(); }
  catch (error) { toast('บันทึกไม่สำเร็จ', error.message, 'error'); }
}

async function saveRiskSettings() {
  const priority = {};
  $$('[data-risk-priority]').forEach(input => priority[input.dataset.riskPriority] = Number(input.value));
  const payload = {
    tp_target_usd: Number($('#tpTargetRange').value),
    sl_target_usd: Number($('#slTargetRange')?.value || 30),
    daily_loss_limit_usd: Number($('#dailyLossRange')?.value || 50),
    use_dynamic_lot: Boolean($('#dynamicLotToggle')?.checked),
    risk_percent: Number($('#riskRange').value),
    default_lot: Number($('#lotInput').value),
    max_positions: Number($('#maxOrdersRange').value),
    cooldown_seconds: Number($('#cooldownRange').value),
    priority_confidence: priority,
  };
  try { await api('/settings', { method: 'POST', body: JSON.stringify(payload) }); toast('บันทึก Risk Settings แล้ว'); await refreshState(); }
  catch (error) { toast('บันทึกไม่สำเร็จ', error.message, 'error'); }
}

function format24HourTime(str, defaultVal = "00:00") {
  if (!str) return defaultVal;
  const cleaned = String(str).trim();
  const match = cleaned.match(/^([0-1]?\d|2[0-3]):?([0-5]\d)?$/);
  if (!match) return defaultVal;
  const h = String(parseInt(match[1], 10)).padStart(2, '0');
  const m = match[2] ? String(parseInt(match[2], 10)).padStart(2, '0') : '00';
  return `${h}:${m}`;
}

async function saveTradingHours() {
  const startInput = $('#tradeTimeStart');
  const endInput = $('#tradeTimeEnd');
  const start = format24HourTime(startInput.value, '00:00');
  const end = format24HourTime(endInput.value, '23:59');
  startInput.value = start;
  endInput.value = end;
  
  const payload = { trading_hours: { start, end } };
  try {
    await api('/settings', { method: 'POST', body: JSON.stringify(payload) });
    toast('บันทึกเวลาเทรดแล้ว', `ช่วงเวลา: ${start} - ${end} (24 ชม.)`);
    await refreshState();
  } catch (error) {
    toast('บันทึกไม่สำเร็จ', error.message, 'error');
  }
}

async function setCurrentMachineTimeStart() {
  const now = new Date();
  const hh = String(now.getHours()).padStart(2, '0');
  const mm = String(now.getMinutes()).padStart(2, '0');
  const currentTimeStr = `${hh}:${mm}`;
  
  const startInput = $('#tradeTimeStart');
  const endInput = $('#tradeTimeEnd');
  startInput.value = currentTimeStr;
  if (!endInput.value) endInput.value = '23:59';
  
  toast('ดึงเวลาเครื่องสำเร็จ', `เวลาปัจจุบัน: ${currentTimeStr} น. (24 ชม.)`);
  await saveTradingHours();
}

async function saveTelegram() {
  const payload = { bot_token: $('#telegramToken').value, chat_id: $('#telegramChatId').value, enabled: $('#telegramEnabled').checked };
  try { await api('/telegram/save', { method: 'POST', body: JSON.stringify(payload) }); $('#telegramToken').value = ''; toast('บันทึก Telegram แล้ว'); await refreshState(); }
  catch (error) { toast('บันทึก Telegram ไม่สำเร็จ', error.message, 'error'); }
}

async function testTelegram() {
  const payload = { bot_token: $('#telegramToken').value, chat_id: $('#telegramChatId').value, text: '✅ NEXORA AI 16 BRAINS: ทดสอบแจ้งเตือน Telegram สำเร็จ' };
  try { await api('/telegram/test', { method: 'POST', body: JSON.stringify(payload) }); toast('ส่งข้อความทดสอบแล้ว'); }
  catch (error) { toast('ทดสอบ Telegram ไม่สำเร็จ', error.message, 'error'); }
}

async function connectMt5() {
  try { const result = await api('/mt5/connect', { method: 'POST', body: '{}' }); toast('เชื่อม MT5 สำเร็จ', result.message); await refreshState(); }
  catch (error) { toast('เชื่อม MT5 ไม่สำเร็จ', error.message, 'error'); }
}

function bindEvents() {
  $$('.nav-item').forEach(button => button.addEventListener('click', () => setView(button.dataset.view)));
  $$('[data-view-target]').forEach(button => button.addEventListener('click', () => setView(button.dataset.viewTarget)));
  $('#mobileMenu').addEventListener('click', () => $('#sidebar').classList.toggle('open'));
  document.addEventListener('click', event => {
    if (window.innerWidth <= 820 && $('#sidebar').classList.contains('open') && !event.target.closest('#sidebar') && !event.target.closest('#mobileMenu')) $('#sidebar').classList.remove('open');
  });

  $('#symbolSelect').addEventListener('change', event => { selectedSymbol = event.target.value; $('#modalSymbol').value = selectedSymbol; refreshChart(); });
  $('#timeframeSelect').addEventListener('change', event => { selectedTimeframe = event.target.value; syncTimeframeButtons(); refreshChart(); });
  $$('.timeframe-buttons button').forEach(button => button.addEventListener('click', () => { selectedTimeframe = button.dataset.tf; $('#timeframeSelect').value = selectedTimeframe; syncTimeframeButtons(); refreshChart(); }));
  function syncTimeframeButtons() { $$('.timeframe-buttons button').forEach(b => b.classList.toggle('active', b.dataset.tf === selectedTimeframe)); }

  document.addEventListener('click', event => {
    const trade = event.target.closest('[data-action]');
    if (trade) openTradeModal(trade.dataset.action);
    const toggle = event.target.closest('[data-toggle-asset]');
    if (toggle) toggleAsset(toggle.dataset.toggleAsset, toggle.dataset.enabled !== 'true');
    const close = event.target.closest('[data-close-ticket]');
    if (close) closePosition(Number(close.dataset.closeTicket));
  });

  $('#positionsBody').addEventListener('click', event => { const row = event.target.closest('tr[data-ticket]'); if (!row) return; selectedPositionTicket = Number(row.dataset.ticket); renderPositions(); });
  $('#closeSelected').addEventListener('click', () => { if (!selectedPositionTicket) return toast('ยังไม่ได้เลือกออเดอร์', 'คลิกแถวใน OPEN POSITIONS ก่อน', 'error'); closePosition(selectedPositionTicket); });
  $('#closeAll').addEventListener('click', closeAllPositions);
  $('#pageCloseAll').addEventListener('click', closeAllPositions);
  $('#autotradeToggle').addEventListener('change', async event => { try { await api('/autotrade', { method: 'POST', body: JSON.stringify({ enabled: event.target.checked }) }); toast(event.target.checked ? 'AutoTrade เปิดแล้ว' : 'AutoTrade ปิดแล้ว'); await refreshState(); } catch (error) { event.target.checked = false; toast('เปลี่ยน AutoTrade ไม่สำเร็จ', error.message, 'error'); } });

  $('#tradeModalClose').addEventListener('click', closeTradeModal);
  $('#tradeModal').addEventListener('click', event => { if (event.target === $('#tradeModal')) closeTradeModal(); });
  $('#tradeModalSubmit').addEventListener('click', submitTrade);
  document.addEventListener('keydown', event => { if (event.key === 'Escape') closeTradeModal(); });

  $$('.asset-tabs button').forEach(button => button.addEventListener('click', () => { activeAssetGroup = button.dataset.group; $$('.asset-tabs button').forEach(b => b.classList.toggle('active', b === button)); renderAssets(); }));
  $('#priorityGrid')?.addEventListener('input', event => { if (event.target.matches('[data-priority-range]')) { const out = $(`[data-priority-output="${event.target.dataset.priorityRange}"]`); if (out) out.textContent = `${event.target.value}%`; } });
  $('#priorityGrid')?.addEventListener('change', event => { if (event.target.matches('[data-priority-range]')) savePriorityRanges(); });
  $('#riskPriorityTableBody')?.addEventListener('input', event => { if (event.target.matches('[data-risk-priority]')) { const out = $(`[data-risk-priority-output="${event.target.dataset.riskPriority}"]`); if (out) out.textContent = `${event.target.value}%`; } });
  $('#riskPriorityTableBody')?.addEventListener('change', event => { if (event.target.matches('[data-risk-priority]')) saveRiskSettings(); });

  $('#tpTargetRange').addEventListener('input', event => { $('#tpTargetOutput').textContent = `${event.target.value} USD`; renderRiskControls(); });
  $('#tpTargetRange').addEventListener('change', saveRiskSettings);
  if ($('#slTargetRange')) {
    $('#slTargetRange').addEventListener('input', event => { $('#slTargetOutput').textContent = `${event.target.value} USD`; renderRiskControls(); });
    $('#slTargetRange').addEventListener('change', saveRiskSettings);
  }
  if ($('#dailyLossRange')) {
    $('#dailyLossRange').addEventListener('input', event => { $('#dailyLossOutput').textContent = `${event.target.value} USD`; renderRiskControls(); });
    $('#dailyLossRange').addEventListener('change', saveRiskSettings);
  }
  if ($('#dynamicLotToggle')) {
    $('#dynamicLotToggle').addEventListener('change', event => {
      const isDyn = event.target.checked;
      $('#dynamicLotStatus').textContent = isDyn ? 'ON' : 'OFF';
      $('#dynamicLotStatus').style.color = isDyn ? '#20a9ff' : '#ff4c56';
      saveRiskSettings();
    });
  }
  $('#maxOrdersRange').addEventListener('input', event => { $('#maxOrdersOutput').textContent = `${event.target.value} ORDERS`; renderRiskControls(); });
  $('#maxOrdersRange').addEventListener('change', saveRiskSettings);
  $('#cooldownRange').addEventListener('input', event => { $('#cooldownOutput').textContent = `${event.target.value} SEC`; renderRiskControls(); });
  $('#cooldownRange').addEventListener('change', saveRiskSettings);
  $('#riskRange').addEventListener('input', event => { $('#riskOutput').textContent = `${Number(event.target.value).toFixed(1)}%`; renderRiskControls(); });
  $('#riskRange').addEventListener('change', saveRiskSettings);
  $('#lotInput').addEventListener('input', () => renderRiskControls());
  $('#lotInput').addEventListener('change', saveRiskSettings);
  $('#saveRisk').addEventListener('click', saveRiskSettings);

  // ——— Risk Sheet Actions & Presets ———
  if ($('#exportRiskCsv')) $('#exportRiskCsv').addEventListener('click', exportRiskSheetCSV);
  document.addEventListener('click', event => {
    const presetBtn = event.target.closest('[data-preset]');
    if (presetBtn) applyRiskPreset(presetBtn.dataset.preset);

    const lotBtn = event.target.closest('[data-set-lot]');
    if (lotBtn) {
      $('#lotInput').value = Number(lotBtn.dataset.setLot).toFixed(2);
      renderRiskControls();
      saveRiskSettings();
    }
  });

  $('#saveTradingHours').addEventListener('click', saveTradingHours);
  if ($('#setCurrentTimeStart')) $('#setCurrentTimeStart').addEventListener('click', setCurrentMachineTimeStart);

  ['#tradeTimeStart', '#tradeTimeEnd'].forEach(id => {
    const el = $(id);
    if (!el) return;
    el.addEventListener('blur', () => {
      const defaultVal = id === '#tradeTimeStart' ? '00:00' : '23:59';
      el.value = format24HourTime(el.value, defaultVal);
    });
  });

  $('#saveTelegram').addEventListener('click', saveTelegram);
  $('#testTelegram').addEventListener('click', testTelegram);
  $('#connectMt5').addEventListener('click', connectMt5);
  $('#refreshSignals').addEventListener('click', () => refreshState({ silent: false }));
  $('#enableAllAssets').addEventListener('click', async () => { for (const asset of appState.assets.filter(a => !a.enabled)) await toggleAsset(asset.symbol, true); });

  window.isSliderDragging = false;
  document.addEventListener('pointerdown', e => { if (e.target.matches('input[type="range"], input[type="number"]')) window.isSliderDragging = true; });
  document.addEventListener('pointerup', () => { window.isSliderDragging = false; });
  document.addEventListener('pointercancel', () => { window.isSliderDragging = false; });

  window.addEventListener('resize', () => { if (chartData) { drawTradingChart($('#tradingChart'), chartData); } renderMetrics(); drawAnalyticsSparklines(); });
}

function getLocalTimezoneString() {
  const offset = -new Date().getTimezoneOffset();
  const sign = offset >= 0 ? '+' : '-';
  const hours = Math.floor(Math.abs(offset) / 60);
  return `UTC${sign}${hours}`;
}

function startClock() {
  const update = () => {
    const now = new Date();
    const hh = String(now.getHours()).padStart(2, '0');
    const mm = String(now.getMinutes()).padStart(2, '0');
    const ss = String(now.getSeconds()).padStart(2, '0');
    const timeStr = `${hh}:${mm}:${ss}`;
    const tzStr = getLocalTimezoneString();
    
    if ($('#liveClock')) $('#liveClock').textContent = timeStr;
    if ($('#topbarTimezone')) $('#topbarTimezone').textContent = tzStr;
    if ($('#compactSessionTz')) $('#compactSessionTz').textContent = tzStr;
    if ($('#sessionsLivePill')) $('#sessionsLivePill').textContent = `${tzStr} LIVE`;
    
    if ($('#view-sessions') && $('#view-sessions').classList.contains('active')) renderSessionPage();
  };
  update(); setInterval(update, 1000);
}

async function bootstrap() {
  bindEvents(); startClock();
  await refreshState({ silent: false });
  await refreshChart();
  pollTimer = setInterval(() => refreshState(), 2200);
  chartPollTimer = setInterval(() => refreshChart(), 3500);
}

bootstrap();
