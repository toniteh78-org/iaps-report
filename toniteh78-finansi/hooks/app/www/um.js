// Umbrel 2.71: подредба за голям екран. Само за Umbrel — телефонът не зарежда този файл.
(() => {
  if (!window.FINANCE_UMBREL) return;
  const L = (b, d, e) => C3(b, d, e);
  const get = (k, d) => { try { const v = JSON.parse(localStorage.getItem(k)); return v ?? d; } catch { return d; } };
  const put = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch {} };
  const app = document.querySelector('.app'), body = document.body;

  const css = document.createElement('style');
  css.textContent = `
#um2Nav,#um2Home,#um2Tools,#um2Add{display:none}
body.um2 #umNav{display:none!important}
html:has(body.um2),html body.um2{height:100%;overflow:hidden}
html body.um2{padding:0 0 0 var(--um2-nav)!important}
html body.um2 .app{display:flex!important;flex-direction:column;height:calc(100vh / var(--uiz,1));max-width:none!important;width:100%;margin:0!important;padding:10px 16px!important;box-sizing:border-box;overflow:auto;gap:12px;align-items:stretch!important}
html body.um2 .app>*{margin:0!important;flex:none;align-self:stretch!important;grid-row-end:auto!important}
html body.um2 .app>header{position:sticky;top:-10px;z-index:50}
html body.um2 .app>section,html body.um2 #n59home{display:none!important}
html body.um2 .app>section.um2-on{display:block!important;width:100%;max-width:var(--um2-max,900px);align-self:center!important;box-sizing:border-box;position:static!important;transform:none!important}
html body.um2 .app>section.um2-on .card-body{display:block!important}
html body.um2.um2-two .app{display:grid!important;grid-template-columns:repeat(2,minmax(0,1fr));grid-auto-rows:auto!important;row-gap:12px!important;align-content:start;align-items:start}
html body.um2.um2-two .app>header,html body.um2.um2-two .app>#backupNote,html body.um2.um2-two .app>#taxNote{grid-column:1/-1}
html body.um2.um2-two .app>section.um2-on{max-width:none}
html body.um2 .app{overflow:hidden}
html body.um2 .app>section.um2-on{overflow:auto!important;overscroll-behavior:contain}
html body.um2.um2-two .app>section.um2-on{align-self:start!important}
html body.um2.um2-journal .app>section.um2-on{max-width:1280px}
html body.um2.um2-journal .app>section#sec-transactions.um2-on{display:flex!important;flex-direction:column;overflow:hidden!important}
html body.um2.um2-journal #sec-transactions>.tx-top{position:static!important;flex:none}
html body.um2.um2-journal #transactionsList{display:flow-root;flex:1 1 0;min-height:0;overflow:auto;max-height:none}
html body.um2.um2-journal #transactionsList>.tx-cal{float:left;width:calc(50% - 7px);position:sticky;top:0}
html body.um2.um2-journal #transactionsList>.tx-cal~*{margin-left:calc(50% + 7px)!important}
html body.um2.um2-home #um2Home{display:grid!important;flex:1 1 0;min-height:0;gap:12px;grid-auto-flow:row dense}
html body.um2 #um2Nav{display:flex;position:fixed;left:0;top:0;height:calc(100vh / var(--uiz,1));width:var(--um2-nav);box-sizing:border-box;padding:8px 9px;flex-direction:column;gap:2px;background:var(--surface);border-right:1px solid var(--border);z-index:200;overflow-y:auto;overscroll-behavior:contain;scrollbar-width:none}
#um2Nav button{flex:none;display:flex;align-items:center;gap:8px;border:0;background:none;color:var(--text);font-family:inherit;font-size:13px;font-weight:600;line-height:1;padding:4px 5px;border-radius:11px;cursor:pointer;text-align:left;min-width:0}
#um2Nav button:hover{background:var(--surface2)}
#um2Nav button.on{background:color-mix(in srgb,var(--accent) 34%,transparent)}
#um2Nav button>span:last-child{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.um2-ic{display:grid;place-items:center;flex:none;width:24px;height:24px}
.um2-ic>*{width:24px!important;height:24px!important;border-radius:8px!important;font-size:13px!important;margin:0!important}
.um2-ic>* svg{width:14px!important;height:14px!important}
.um2-hd{font-size:10px;font-weight:800;letter-spacing:.08em;text-transform:uppercase;color:var(--muted);padding:5px 5px 1px;flex:none}
.um2-g{display:grid;grid-template-columns:1fr 1fr;flex:none}
@media (max-height:760px){html body #um2Nav{padding-top:4px!important;gap:1px}#um2Nav button:not(.um2-add){padding:2px 5px!important}#um2Nav button.um2-add{padding:7px!important}#um2Nav .um2-ic,#um2Nav .um2-ic>*{width:21px!important;height:21px!important}#um2Nav{scrollbar-width:thin!important}}
#um2Nav .um2-add{justify-content:center;background:linear-gradient(150deg,#a594ff,#6d4df2);color:#fff;font-size:14px;padding:10px;box-shadow:inset 0 1px 0 rgba(255,255,255,.45)}
#um2Nav .um2-add:hover{background:linear-gradient(150deg,#a594ff,#6d4df2);filter:brightness(1.1)}
#um2Nav .um2-chev{align-self:flex-end;justify-content:center;width:30px;height:22px;background:var(--surface2);color:var(--muted);font-size:16px}
body.um2.um2-slim #um2Nav .um2-g{grid-template-columns:1fr}
body.um2.um2-slim #um2Nav button{justify-content:center;padding:3px 0}
body.um2.um2-slim #um2Nav button.um2-add{padding:9px 0}
body.um2.um2-slim #um2Nav .um2-chev{align-self:center}
body.um2.um2-slim #um2Nav .um2-tx,body.um2.um2-slim #um2Nav .um2-hd{display:none}
body.um2 #um2Tools{display:none;margin-left:auto;gap:8px;align-items:center}
body.um2.um2-home #um2Tools{display:flex}
#um2Tools button{border:1px solid var(--border);background:var(--surface2);color:var(--text);font-family:inherit;font-weight:700;font-size:13px;padding:9px 13px;border-radius:12px;cursor:pointer}
#um2Tools button.pri{background:linear-gradient(150deg,#a594ff,#6d4df2);color:#fff;border-color:transparent}
.um2-w{position:relative;min-width:0;min-height:0;background:color-mix(in srgb,var(--surface) 82%,transparent);border:1px solid var(--border);border-radius:22px;padding:14px 16px;box-sizing:border-box;cursor:pointer;display:flex;flex-direction:column;gap:8px}
.um2-w>.um2-b{flex:1;min-height:0;overflow:hidden;display:flex;flex-direction:column;gap:7px}
.um2-w.net{background:linear-gradient(135deg,color-mix(in srgb,var(--accent) 52%,var(--surface)),var(--surface))}
.um2-t{font-weight:800;font-size:14px;display:flex;align-items:center;gap:8px}
.um2-big{font-size:34px;font-weight:800;letter-spacing:-.02em;white-space:nowrap}
.um2-S .um2-big{font-size:28px}
.um2-mu{color:var(--muted);font-size:12px}
.um2-row{display:flex;align-items:center;gap:10px;font-size:13px}
.um2-row b{margin-left:auto;white-space:nowrap}
.um2-row>span.um2-n{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;min-width:0}
.um2-bar{height:7px;border-radius:7px;background:var(--surface2);overflow:hidden}.um2-bar i{display:block;height:100%;border-radius:7px}
.um2-tiles{display:grid;gap:8px;grid-template-columns:repeat(auto-fill,minmax(110px,1fr));grid-auto-rows:minmax(64px,1fr);flex:1;min-height:0;overflow:hidden}
.um2-tile{border-radius:14px;padding:9px 11px;color:#fff;background:linear-gradient(160deg,#6cb4ff,#2f86f0 55%);box-shadow:inset 0 1px 0 rgba(255,255,255,.45);display:flex;flex-direction:column;justify-content:space-between;font-size:12px;font-weight:700;overflow:hidden;white-space:nowrap}
.um2-tile b{font-size:18px}
.um2-acts{display:grid;grid-template-columns:1fr 1fr;gap:8px;flex:1;min-height:0}
.um2-M .um2-acts{grid-template-columns:repeat(4,1fr)}
.um2-acts button{border:1px solid var(--border);background:var(--surface2);color:var(--text);border-radius:16px;font-family:inherit;font-weight:700;font-size:12px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:5px;cursor:pointer;min-height:0;overflow:hidden}
.um2-S .um2-acts button>span:last-child{display:none}
.um2-cal{display:grid;grid-template-columns:repeat(7,1fr);grid-auto-rows:1fr;gap:5px;flex:1;min-height:0;text-align:center;font-weight:700;font-size:12px}
.um2-cal i{font-style:normal;display:grid;place-items:center;border-radius:9px;border:1px solid var(--border);background:var(--surface2);min-height:0}
.um2-cal i.e{border:0;background:none}
.um2-cal i.h{border:0;background:none;color:var(--muted);font-size:10px}
.um2-cal i.s{background:linear-gradient(150deg,#5b5390,#43307c)}
.um2-cal i.x{background:linear-gradient(150deg,#fb7185,#e11d48);color:#fff}
.um2-cal i.n{border-color:#a78bfa}
body.um2-edit .um2-w{border:1px dashed var(--accent);cursor:default}
.um2-ed{position:absolute;left:8px;right:8px;bottom:8px;display:flex;gap:4px;justify-content:center;background:var(--bg);border:1px solid var(--border);border-radius:12px;padding:4px;z-index:2}
.um2-ed button{border:0;background:none;color:var(--muted);font-family:inherit;font-weight:700;font-size:11px;padding:5px 8px;border-radius:8px;cursor:pointer}
.um2-ed button.on{background:linear-gradient(150deg,#a594ff,#6d4df2);color:#fff}
.um2-del{position:absolute;left:-6px;top:-6px;width:26px;height:26px;border-radius:50%;border:0;background:linear-gradient(150deg,#fb7185,#e11d48);color:#fff;font-weight:800;font-size:17px;line-height:1;cursor:pointer;z-index:3}
body.um2.um2-edit #um2Add{display:flex;position:fixed;right:0;top:0;height:calc(100vh / var(--uiz,1));width:270px;flex-direction:column;gap:2px;overflow-y:auto;background:var(--surface);border-left:1px solid var(--border);padding:16px 12px;box-sizing:border-box;z-index:200}
html body.um2.um2-edit{padding-right:270px!important}
.um2-ar{display:flex;align-items:center;gap:8px;padding:8px 0;border-bottom:1px solid var(--border);font-size:13px;font-weight:600}
.um2-ar span:nth-child(2){flex:1}
.um2-ar button{width:28px;height:28px;border-radius:9px;border:0;background:var(--surface2);color:var(--text);font-weight:700;font-family:inherit;cursor:pointer}`;
  document.head.appendChild(css);

  // ---------- страници ----------
  const PAGES = {
    home: [], wallets: ['sec-wallets'], budgets: ['sec-budgets'], contracts: ['sec-contracts'], pockets: ['sec-pockets'],
    stats: ['anTiles', 'sec-stats'], journal: ['sec-transactions'],
    invest: ['sec-assets', 'sec-invstats'], bitcoin: ['sec-wishlist'], trips: ['sec-trips']
  };
  const pageOfSec = id => Object.keys(PAGES).find(k => PAGES[k].includes(id));
  let page = 'home', edit = false, pageNo = 0;
  // CSP не пуска eval — изпълняваме действието като обикновен бутон с onclick
  const run = js => { const b = document.createElement('button'); b.hidden = true; b.setAttribute('onclick', js); body.appendChild(b); b.click(); b.remove(); };
  const wide = () => innerWidth >= 700;

  const nav = document.createElement('nav'); nav.id = 'um2Nav'; body.appendChild(nav);
  const home = document.createElement('div'); home.id = 'um2Home'; app.appendChild(home);
  const add = document.createElement('aside'); add.id = 'um2Add'; body.appendChild(add);
  const tools = document.createElement('div'); tools.id = 'um2Tools';
  const header = app.querySelector(':scope>header'), h1 = header?.querySelector('h1');
  if (h1) h1.after(tools); else header?.appendChild(tools);

  // ---------- лентата: взима всичко от менюто на приложението, за да не липсва нищо ----------
  const pageForJs = js => {
    const m = /goTo\('[a-z]+','(sec-[a-z]+)'\)/.exec(js); if (m) return pageOfSec(m[1]);
    const v = /goView\('([a-z]+)'\)/.exec(js); if (v) return { money: 'wallets', stats: 'stats', invest: 'invest', journal: 'journal', bitcoin: 'bitcoin', home: 'home' }[v[1]];
    if (/openBudgetsSheet/.test(js)) return 'budgets';
    if (/n66GoTrips/.test(js)) return document.getElementById('sec-trips') ? 'trips' : '';
    return '';
  };
  function menu() {
    const d = document.createElement('div');
    try { d.innerHTML = drBody(''); } catch (e) { console.error(e); }
    const groups = []; let g = null;
    const item = b => {
      const ic = b.firstElementChild, tx = [...b.querySelectorAll(':scope>span')].filter(s => s !== ic && !s.classList.contains('dr-chev'))[0];
      return { l: (tx || b).textContent.trim(), ic: ic ? ic.outerHTML : '', js: b.getAttribute('onclick') || '' };
    };
    for (const el of d.querySelectorAll('.dr-hd,button.dr-item')) {
      if (el.classList.contains('dr-hd')) { g = { h: el.textContent.trim(), l: [] }; groups.push(g); continue; }
      if (!g) { g = { h: '', l: [] }; groups.push(g); }
      if (el.classList.contains('dr-mini')) { if (g.h !== L('Приложение', 'App', 'App')) { g = { h: L('Приложение', 'App', 'App'), l: [] }; groups.push(g); } }
      g.l.push(item(el));
    }
    const last = groups[groups.length - 1];
    if (last) last.l.push({ l: 'Umbrel', ic: nsq('sync', '#22C55E', 24, 8), js: 'openUmbrel()' });
    return groups;
  }
  let M = [];
  function paintNav() {
    M = menu();
    const btn = (it, i, j) => `<button type="button" title="${esc(it.l)}" data-i="${i}" data-j="${j}" class="${pageForJs(it.js) === page && page !== 'home' ? 'on' : ''}"><span class="um2-ic">${it.ic}</span><span class="um2-tx">${esc(it.l)}</span></button>`;
    const slim = body.classList.contains('um2-slim');
    nav.innerHTML = `<button type="button" class="um2-chev" data-a="slim" aria-label="${L('Лента', 'Leiste', 'Sidebar')}">${slim ? '›' : '‹'}</button>`
      + `<button type="button" class="um2-add" data-a="add">+<span class="um2-tx">${L('Запис', 'Eintrag', 'Entry')}</span></button>`
      + `<button type="button" data-a="home" title="${L('Начало', 'Start', 'Home')}" class="${page === 'home' ? 'on' : ''}"><span class="um2-ic">${nsq('wallet', '#8B5CF6', 24, 8)}</span><span class="um2-tx">${L('Начало', 'Start', 'Home')}</span></button>`
      + M.map((g, i) => `<div class="um2-hd">${esc(g.h)}</div><div class="um2-g">${g.l.map((it, j) => btn(it, i, j)).join('')}</div>`).join('');
  }
  nav.onclick = e => {
    const b = e.target.closest('button'); if (!b) return;
    if (b.dataset.a === 'slim') { put('finance_um_slim', !body.classList.contains('um2-slim')); return paint(); }
    if (b.dataset.a === 'add') return openPlus();
    if (modal.classList.contains('show')) closeModal();
    try { closeSheet(); } catch {}
    if (b.dataset.a === 'home') return go('home');
    const it = M[b.dataset.i]?.l[b.dataset.j]; if (!it) return;
    const p = pageForJs(it.js);
    if (p) return go(p);
    run(it.js);
  };

  // ---------- значки ----------
  const state = () => viewOf(loadState());
  const month = s => { const ym = todayStr().slice(0, 7), t = shareView(s).transactions.filter(x => x.date?.startsWith(ym) && !isSettle(x)); return { list: t, out: sumAmt(t.filter(x => x.type === 'expense')), inc: sumAmt(t.filter(x => x.type === 'income')) }; };
  const rows = (arr, n, empty) => arr.slice(0, n).join('') || `<div class="um2-mu">${empty}</div>`;
  const row = (l, v, col, ic = '') => `<div class="um2-row">${ic}<span class="um2-n">${esc(l)}</span><b style="${col ? 'color:' + col : ''}">${v}</b></div>`;
  const none = () => L('Още няма нищо тук.', 'Noch nichts da.', 'Nothing here yet.');
  const big = (v, sub, col) => `<div class="um2-big" style="${col ? 'color:' + col : ''}">${v}</div><div class="um2-mu">${sub}</div>`;
  const TM = () => L('този месец', 'diesen Monat', 'this month');
  const netText = () => (typeof LAST_NET === 'number' ? fmtEur(LAST_NET) : '—');
  const W = {
    net: { n: () => L('Нето', 'Netto', 'Net worth'), ic: 'wallet', c: '#8B5CF6', p: '', h: (s) => { const m = month(s); return big(netText(), `${TM()} +${fmtEur(m.inc)} / −${fmtEur(m.out)}`); } },
    quick: { n: () => L('Бързи бутони', 'Schnellknöpfe', 'Quick actions'), ic: 'plus', c: '#8B5CF6', p: '', h: () => `<div class="um2-acts">${[['minus', '#F43F5E', L('Разход', 'Ausgabe', 'Expense'), "openQuickAdd('expense')"], ['plus', '#22C55E', L('Приход', 'Einnahme', 'Income'), "openQuickAdd('income')"], ['swap', '#8B5CF6', L('Превод', 'Umbuchung', 'Transfer'), 'openTransferModal()'], ['camera', '#F59E0B', L('Бележка', 'Beleg', 'Receipt'), 'n59Receipt()']].map(([i, c, l, js]) => `<button type="button" data-js="${js}">${nsq(i, c, 32, 11)}<span>${l}</span></button>`).join('')}</div>` },
    out: { n: () => L('Разходи', 'Ausgaben', 'Expenses'), ic: 'minus', c: '#F43F5E', p: 'journal', h: s => big('−' + fmtEur(month(s).out), TM(), 'var(--red)') },
    inc: { n: () => L('Приходи', 'Einnahmen', 'Income'), ic: 'plus', c: '#22C55E', p: 'journal', h: s => big('+' + fmtEur(month(s).inc), TM(), 'var(--green)') },
    cal: { n: () => L('Календар', 'Kalender', 'Calendar'), ic: 'journal', c: '#3B82F6', p: 'journal', h: s => {
      const now = new Date(), y = now.getFullYear(), mo = now.getMonth(), days = new Date(y, mo + 1, 0).getDate(), lead = (new Date(y, mo, 1).getDay() + 6) % 7;
      const by = {}; month(s).list.filter(t => t.type === 'expense').forEach(t => { const d = +t.date.slice(8); by[d] = (by[d] || 0) + t.amount; });
      const max = Math.max(0, ...Object.values(by));
      let h = L('П В С Ч П С Н', 'M D M D F S S', 'M T W T F S S').split(' ').map(x => `<i class="h">${x}</i>`).join('') + '<i class="e"></i>'.repeat(lead);
      for (let d = 1; d <= days; d++) h += `<i class="${by[d] ? (by[d] === max ? 'x' : 's') : ''} ${d === now.getDate() ? 'n' : ''}" title="${by[d] ? fmtEur2(by[d]) : ''}">${d}</i>`;
      return `<div class="um2-cal">${h}</div>`;
    } },
    last: { n: () => L('Последни записи', 'Letzte Einträge', 'Recent entries'), ic: 'journal', c: '#EC4899', p: 'journal', h: (s, size) => {
      const t = [...s.transactions].filter(x => x.type !== 'transfer' && !isSettle(x)).sort((a, b) => b.date.localeCompare(a.date));
      return rows(t.map(x => { const ci = catInfo(s, x.type, x.category); return row(x.note || ci.label || '', (x.type === 'expense' ? '−' : '+') + fmtEur2(x.amount), x.type === 'expense' ? '' : 'var(--green)', `<span class="um2-ic"><span class="n57-sq" style="background:${ci.color};--sc:${ci.color}">${cicoInner(ci.icon)}</span></span>`); }), size === 'L' ? 12 : size === 'M' ? 4 : 3, none());
    } },
    bud: { n: () => L('Бюджети', 'Budgets', 'Budgets'), ic: 'target', c: '#22C55E', p: 'budgets', h: (s, size) => rows(Object.entries(s.budgets || {}).map(([k, b]) => {
      const ci = catInfo(s, 'expense', k), from = getPeriodStart(b.period), spent = sumAmt(shareView(s).transactions.filter(t => t.type === 'expense' && t.category === k && t.date >= from)), p = b.amount ? spent / b.amount * 100 : 0;
      return `<div><div class="um2-row"><span class="um2-n">${esc(ci.label)}</span><b class="um2-mu">${fmtEur(spent)} / ${fmtEur(b.amount)}</b></div><div class="um2-bar"><i style="width:${Math.min(100, p)}%;background:${p > 100 ? 'var(--red)' : ci.color}"></i></div></div>`;
    }), size === 'L' ? 9 : size === 'M' ? 3 : 2, none()) },
    acc: { n: () => L('Моите пари', 'Mein Geld', 'My money'), ic: 'bank', c: '#3B82F6', p: 'wallets', h: (s, size) => size === 'S'
      ? rows((s.wallets || []).map(w => row(w.name, fmtEur(+w.balance || 0))), 3, none())
      : `<div class="um2-tiles">${(s.wallets || []).map(w => `<div class="um2-tile"><span>${esc(w.name)}</span><b>${fmtEur(+w.balance || 0)}</b></div>`).join('')}</div>` },
    pots: { n: () => L('Джобове', 'Töpfe', 'Pots'), ic: 'pig', c: '#F59E0B', p: 'pockets', h: (s, size) => rows((s.pockets || []).map(p => row(p.name, fmtEur(+p.balance || 0))), size === 'L' ? 12 : 3, none()) },
    con: { n: () => L('Договори', 'Verträge', 'Contracts'), ic: 'receipt', c: '#0EA5E9', p: 'contracts', h: (s, size) => rows((s.contracts || []).filter(c => c.active !== false).map(c => row(c.name || c.title || c.key || '', fmtEur2(+c.amount || 0))), size === 'L' ? 12 : 3, none()) },
    inv: { n: () => L('Портфолио', 'Portfolio', 'Portfolio'), ic: 'chart', c: '#8B5CF6', p: 'invest', h: () => big(esc(document.getElementById('heroInvest')?.textContent || '—'), L('инвестиции', 'Investments', 'investments')) },
    run: { n: () => L('Месеци живот', 'Reichweite', 'Runway'), ic: 'hour', c: '#14B8A6', p: '', js: 'openRunway()', h: () => big(esc(document.getElementById('heroMonths')?.textContent || '—'), L('общо', 'gesamt', 'total'), 'var(--green)') }
  };
  const SIZES = { S: [1, 1], M: [2, 1], L: [2, 2] };
  const DEF = [['net', 'M'], ['out', 'S'], ['inc', 'S'], ['cal', 'L'], ['bud', 'M'], ['acc', 'M']];
  const layout = () => { const v = get('finance_um_home', DEF); return Array.isArray(v) ? v.filter(x => W[x?.[0]] && SIZES[x?.[1]]) : DEF; };
  const save = v => { put('finance_um_home', v); paint(); };

  // колко колони и реда се събират, и коя значка на коя страница отива (без скрол надолу)
  function pack(list, cols, nrows) {
    const pages = [];
    for (const it of list) {
      const [w0, h0] = SIZES[it[1]], w = Math.min(w0, cols), h = Math.min(h0, nrows);
      let done = false;
      for (let p = 0; !done; p++) {
        const grid = pages[p] || (pages[p] = { cells: new Set(), items: [] });
        for (let r = 0; r + h <= nrows && !done; r++) for (let c = 0; c + w <= cols && !done; c++) {
          const need = []; for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) need.push((r + y) + ':' + (c + x));
          if (need.some(k => grid.cells.has(k))) continue;
          need.forEach(k => grid.cells.add(k)); grid.items.push({ it, c, r, w, h }); done = true;
        }
      }
    }
    return pages;
  }
  function paintHome() {
    const s = state(), list = layout();
    const width = home.clientWidth || (innerWidth - 300), height = home.clientHeight || 600;
    const cols = width >= 900 ? 4 : width >= 560 ? 3 : 2, nrows = Math.max(2, Math.min(height >= 900 ? 4 : 3, Math.floor((height + 12) / 190)));
    const pages = pack(list, cols, nrows); pageNo = Math.max(0, Math.min(pageNo, pages.length - 1));
    home.style.gridTemplateColumns = `repeat(${cols},minmax(0,1fr))`;
    // ако всичко е на една страница и остават празни редове, значките запълват височината
    const used1 = pages.length === 1 ? Math.max(2, ...pages[0].items.map(x => x.r + x.h)) : nrows;
    home.style.gridTemplateRows = `repeat(${used1},minmax(0,1fr))`;
    home.innerHTML = (pages[pageNo]?.items || []).map(({ it, c, r, w, h }) => {
      const [k, size] = it, d = W[k], i = list.indexOf(it);
      let inner = ''; try { inner = d.h(s, size); } catch (e) { console.error(k, e); }
      const ed = edit ? `<button type="button" class="um2-del" data-del="${i}" aria-label="−">−</button><div class="um2-ed"><button type="button" data-mv="${i}" data-d="-1">‹</button>${Object.keys(SIZES).map(z => `<button type="button" data-size="${i}" data-z="${z}" class="${z === size ? 'on' : ''}">${{ S: L('М', 'K', 'S'), M: L('С', 'M', 'M'), L: L('Г', 'G', 'L') }[z]}</button>`).join('')}<button type="button" data-mv="${i}" data-d="1">›</button></div>` : '';
      return `<div class="um2-w um2-${size} ${k}" data-k="${k}" style="grid-column:${c + 1}/span ${w};grid-row:${r + 1}/span ${h}"><div class="um2-t"><span class="um2-ic">${nsq(d.ic, d.c, 24, 8)}</span>${esc(d.n())}</div><div class="um2-b">${inner}</div>${ed}</div>`;
    }).join('') || `<div class="um2-mu">${L('Натисни „Подреди“, за да добавиш значки.', 'Tippe auf „Anordnen“, um Kacheln hinzuzufügen.', 'Press “Arrange” to add widgets.')}</div>`;
    tools.innerHTML = (pages.length > 1 ? `<button type="button" data-pg="-1" ${pageNo ? '' : 'disabled'}>‹</button><span class="um2-mu">${pageNo + 1} / ${pages.length}</span><button type="button" data-pg="1" ${pageNo < pages.length - 1 ? '' : 'disabled'}>›</button>` : '')
      + `<button type="button" data-edit class="${edit ? 'pri' : ''}">${edit ? L('Готово', 'Fertig', 'Done') : L('Подреди', 'Anordnen', 'Arrange')}</button>`;
    const used = new Set(list.map(x => x[0]));
    add.innerHTML = `<b style="font-size:18px">${L('Добави значка', 'Kachel hinzufügen', 'Add widget')}</b><div class="um2-mu" style="margin:4px 0 8px">${L('М, С, Г = малка, средна, голяма', 'K, M, G = klein, mittel, groß', 'S, M, L = small, medium, large')}</div>`
      + Object.entries(W).filter(([k]) => !used.has(k)).map(([k, d]) => `<div class="um2-ar"><span class="um2-ic">${nsq(d.ic, d.c, 24, 8)}</span><span>${esc(d.n())}</span>${Object.keys(SIZES).map(z => `<button type="button" data-new="${k}" data-z="${z}">${{ S: L('М', 'K', 'S'), M: L('С', 'M', 'M'), L: L('Г', 'G', 'L') }[z]}</button>`).join('')}</div>`).join('');
  }
  home.onclick = e => {
    const q = e.target.closest('[data-js]'); if (q && !edit) return void run(q.dataset.js);
    const b = e.target.closest('button');
    if (edit) {
      const l = layout();
      if (b?.dataset.del != null) { l.splice(+b.dataset.del, 1); return save(l); }
      if (b?.dataset.size != null) { l[+b.dataset.size] = [l[+b.dataset.size][0], b.dataset.z]; return save(l); }
      if (b?.dataset.mv != null) { const i = +b.dataset.mv, j = i + +b.dataset.d; if (j >= 0 && j < l.length) { [l[i], l[j]] = [l[j], l[i]]; save(l); } }
      return;
    }
    const w = e.target.closest('.um2-w'); if (!w) return;
    const d = W[w.dataset.k];
    if (d.js) run(d.js); else if (d.p) go(d.p);
  };
  add.onclick = e => { const b = e.target.closest('[data-new]'); if (b) { const l = layout(); l.push([b.dataset.new, b.dataset.z]); save(l); } };
  tools.onclick = e => {
    const b = e.target.closest('button'); if (!b) return; e.stopPropagation();
    if (b.dataset.pg) pageNo += +b.dataset.pg; else edit = !edit;
    paint();
  };

  // ---------- рисуване ----------
  // дългите списъци се скролват вътре в картата, екранът не слиза надолу
  function fit() {
    requestAnimationFrame(() => {
      const z = parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--uiz')) || 1;
      for (const el of app.querySelectorAll(':scope>section')) {
        el.style.maxHeight = ''; el.style.height = '';
        if (body.classList.contains('um2') && el.classList.contains('um2-on')) el.style.maxHeight = Math.max(200, (innerHeight - el.getBoundingClientRect().top) / z - 10) + 'px';
        if (el.id === 'sec-transactions' && body.classList.contains('um2-journal')) el.style.height = el.style.maxHeight;
      }
    });
  }
  let busy = false;
  function paint() {
    if (busy) return; busy = true;
    try {
      const on = wide();
      body.classList.toggle('um2', on);
      if (!on) return;
      const slim = get('finance_um_slim', null) ?? innerWidth < 1100;
      body.classList.toggle('um2-slim', !!slim);
      body.style.setProperty('--um2-nav', slim ? '56px' : '290px');
      body.classList.toggle('um2-home', page === 'home');
      body.classList.toggle('um2-journal', page === 'journal' && innerWidth >= 1100);
      body.classList.toggle('um2-edit', edit && page === 'home');
      const secs = PAGES[page] || [];
      let shown = 0;
      for (const el of app.querySelectorAll(':scope>section')) {
        const v = secs.includes(el.id) && !el.classList.contains('an-empty');
        el.classList.toggle('um2-on', v);
        if (v) { el.classList.remove('collapsed'); shown++; }
      }
      body.classList.toggle('um2-two', shown > 1 && innerWidth >= 1200);
      paintNav();
      if (page === 'home') paintHome();
      fit();
    } catch (e) { console.error(e); } finally { busy = false; }
  }
  function go(p) {
    if (!PAGES[p]) p = 'home';
    page = p; edit = false; paint();
    app.scrollTop = 0; window.scrollTo(0, 0);
  }

  // всички препратки в приложението (плочки, известия, търсене) водят до правилната страница
  const _goView = goView;
  goView = function (t) {
    if (!wide() || VIEW_ACTIONS[t]) return _goView.apply(this, arguments);
    closeDrawer(); go({ money: 'wallets', home: 'home' }[t] || t);
  };
  const _goTo = goTo;
  goTo = function (tab, sec) {
    if (!wide()) return _goTo.apply(this, arguments);
    closeDrawer(); go(pageOfSec(sec) || { money: 'wallets' }[tab] || tab);
    document.getElementById(sec)?.classList.remove('collapsed');
  };
  const _siv = Element.prototype.scrollIntoView;
  Element.prototype.scrollIntoView = function (...a) {
    const sec = wide() && this.closest?.('.app>section');
    if (sec && !sec.classList.contains('um2-on')) { const p = pageOfSec(sec.id); if (p) go(p); }
    return _siv.apply(this, a);
  };
  const _render = render;
  render = function () { const x = _render.apply(this, arguments); paint(); return x; };
  let t = 0; addEventListener('resize', () => { clearTimeout(t); t = setTimeout(paint, 120); });
  paint(); setTimeout(paint, 700);
})();
