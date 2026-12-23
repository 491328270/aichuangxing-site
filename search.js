/* 原搜索入口全量：加载 products.json（两店全量静态数据）筛选直达；手机端标题截断、价格右对齐不重叠 */
(function () {
  var input = document.getElementById('q');
  var panel = document.getElementById('qpanel');
  var clear = document.getElementById('qclear');
  var box = document.getElementById('bigsearch');
  if (!input || !panel) return; var _c=input.cloneNode(); input.parentNode.replaceChild(_c,input); input=_c; if(clear){var _cc=clear.cloneNode(true); clear.parentNode.replaceChild(_cc,clear); clear=_cc;} document.querySelectorAll('.bs-hot button').forEach(function(b){var n=b.cloneNode(true); b.parentNode.replaceChild(n,b);});
  var st = document.createElement('style');
  st.textContent =
    '#qpanel{box-sizing:border-box;max-width:calc(100vw - 20px);overflow-x:hidden}' +
    '#qpanel .bs-item{display:flex!important;align-items:center;gap:8px;box-sizing:border-box;width:100%;min-width:0}' +
    '#qpanel .bs-main{flex:1 1 auto;min-width:0;overflow:hidden}' +
    '#qpanel .bs-name{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}' +
    '#qpanel .bs-desc{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}' +
    '#qpanel .bs-item>.bs-shop{flex:0 0 auto;white-space:nowrap}' +
    '#qpanel .bs-price{flex:0 0 auto;margin-left:auto;text-align:right;white-space:nowrap}' +
    '#qpanel .bs-head,#qpanel .bs-foot{box-sizing:border-box;overflow-wrap:anywhere}' +
    '@media (max-width:640px){#qpanel .bs-item{gap:6px;padding-left:10px;padding-right:10px}' +
    '#qpanel .bs-desc{display:none}#qpanel .bs-name{font-size:13px}' +
    '#qpanel .bs-item>.bs-shop{font-size:11px;padding:1px 5px}' +
    '#qpanel .bs-price{font-size:13px}}';
  document.head.appendChild(st);
  var items = [], seen = {};
  function esc(s) { return String(s).replace(/[&<>"']/g, function (c) { return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]; }); }
  function okHref(h) { if (/G98166167|G78015626|ygn8o2/.test(String(h||''))) return false;
    return /^https:\/\/(wzyp\.cn\/item\/[A-Za-z0-9_-]+|www\.16688\.com\.cn\/goods\/[A-Za-z0-9_-]+)/.test(String(h || ''));
  }
  function add(name, desc, price, shop, href, ld) {
    if (!name || !okHref(href)) return;
    var k = href;
    if (seen[k]) return;
    seen[k] = 1;
    items.push({name: name, desc: desc, price: price, shop: shop, href: href, ld: ld,
      text: (name + ' ' + desc + ' ' + shop).toLowerCase()});
  }
  document.querySelectorAll('main .card').forEach(function (c) {
    var h = c.querySelector('h3'), p = c.querySelector('.price b'),
        t = c.querySelector('.tag'), d = c.querySelector('.desc');
    if (h) add(h.textContent.trim(), d ? d.textContent.trim() : '',
      p ? p.textContent.trim() : '', t ? t.textContent.trim() : '', c.href,
      !!(t && t.classList.contains('ld')));
  });
  fetch('/products.json', {cache: 'no-cache'}).then(function (r) { return r.json(); })
    .then(function (d) {
      (d.items || []).forEach(function (a) {
        var shop = a[3] === '链动' ? '链动店' : '16688店';
        add(a[0], shop + ' · 两店全量商品',
          a[1] == null ? '进店看价' : '¥' + Number(a[1]).toFixed(2),
          shop, a[2], a[3] === '链动');
      });
      if (input.value.trim()) render();
    }).catch(function () {});
  function shopBtns(q) {
    return '<div class="bs-foot"><div>已搜两店全量商品共 ' + items.length +
      ' 件，点结果直达商品页；也可进店继续逛。</div>' +
      '<div class="bs-shops">' +
      '<a class="bs-shop" href="https://wzyp.cn/shop/DW68ZEA2" target="_blank" rel="noopener">链动店（全量）→</a>' +
      '<a class="bs-shop" href="https://www.16688.com.cn/shop/S229772" target="_blank" rel="noopener">16688店（全量）→</a>' +
      '</div></div>';
  }
  function render() {
    var q = input.value.trim().toLowerCase();
    if (clear) clear.hidden = !input.value;
    if (!q) { panel.hidden = true; panel.innerHTML = ''; return; }
    var words = q.split(/\s+/);
    var res = items.filter(function (x) {
      return words.every(function (w) { return x.text.indexOf(w) > -1; });
    });
    res.sort(function (a, b) {
      return (parseFloat(String(a.price).replace('¥', '')) || 1e9) -
             (parseFloat(String(b.price).replace('¥', '')) || 1e9);
    });
    var show = res.slice(0, 30);
    panel.innerHTML =
      '<div class="bs-head">找到 <b>' + res.length + '</b> 件（两店全量共 ' + items.length +
      ' 件）· 按价格低→高 · 点结果直达商品页</div>' +
      (show.length ? show.map(function (x) {
        return '<a class="bs-item" href="' + esc(x.href) + '" target="_blank" rel="noopener" title="' + esc(x.name) + '">' +
          '<span class="bs-main"><span class="bs-name">' + esc(x.name) + '</span>' +
          '<span class="bs-desc">' + esc(x.desc) + '</span></span>' +
          '<span class="bs-shop ' + (x.ld ? 'ld' : '') + '">' + esc(x.shop) + '</span>' +
          '<span class="bs-price">' + esc(x.price) + '</span></a>';
      }).join('') : '<div class="bs-empty">没找到，换个词试试，或进店逛逛。</div>') +
      shopBtns(q);
    panel.hidden = false;
  }
  input.addEventListener('input', render);
  input.addEventListener('focus', function () { if (input.value.trim()) render(); });
  input.addEventListener('keydown', function (e) {
    if (e.key === 'Enter') {
      var first = panel.querySelector('.bs-item');
      if (first) window.open(first.href, '_blank', 'noopener');
    } else if (e.key === 'Escape') { panel.hidden = true; }
  });
  if (clear) clear.addEventListener('click', function () {
    input.value = ''; render(); input.focus();
  });
  document.querySelectorAll('.bs-hot button').forEach(function (b) {
    b.addEventListener('click', function () {
      input.value = b.getAttribute('data-k') || b.textContent.trim();
      render(); input.focus();
    });
  });
  document.addEventListener('click', function (e) {
    if (box && !box.contains(e.target)) panel.hidden = true;
  });
})();
