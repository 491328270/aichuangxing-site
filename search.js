/* 原搜索入口全量：加载 products.json（两店全量静态数据）筛选直达 */
(function () {
  var input = document.getElementById('q');
  var panel = document.getElementById('qpanel');
  var clear = document.getElementById('qclear');
  var box = document.getElementById('bigsearch');
  if (!input || !panel) return;
  var items = [], seen = {};
  function esc(s) { return String(s).replace(/[&<>"']/g, function (c) { return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]; }); }
  function add(name, desc, price, shop, href, ld) {
    var k = name + '|' + href;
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
        return '<a class="bs-item" href="' + esc(x.href) + '" target="_blank" rel="noopener">' +
          '<span class="bs-main"><span class="bs-name">' + esc(x.name) + '</span>' +
          '<span class="bs-desc">' + esc(x.desc) + '</span></span>' +
          '<span class="bs-shop ' + (x.ld ? 'ld' : '') + '">' + esc(x.shop) + '</span>' +
          '<span class="bs-price">' + esc(x.price) + '</span></a>';
      }).join('') : '<div class="bs-empty">没找到「' + esc(input.value.trim()) + '」，换个词试试</div>') +
      shopBtns(q);
    panel.hidden = false;
  }
  input.addEventListener('input', render);
  input.addEventListener('focus', render);
  input.addEventListener('keydown', function (e) {
    if (e.key === 'Enter') {
      var first = panel.querySelector('.bs-item');
      if (first) window.open(first.href, '_blank');
    }
    if (e.key === 'Escape') panel.hidden = true;
  });
  if (clear) clear.addEventListener('click', function () {
    input.value = ''; render(); input.focus();
  });
  document.querySelectorAll('.bs-hot button').forEach(function (b) {
    b.addEventListener('click', function () {
      input.value = b.textContent.trim(); render(); input.focus();
    });
  });
  document.addEventListener('click', function (e) {
    if (box && !box.contains(e.target)) panel.hidden = true;
  });
})();
