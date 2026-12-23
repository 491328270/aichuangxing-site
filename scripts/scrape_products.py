# -*- coding: utf-8 -*-
"""抓两店全量商品生成 products.json，供站内原搜索下拉筛选。
链动接口对机房 IP 返回 ESA 滑动验证，改用无头浏览器过滑块后同源拉接口；
16688 直接 POST 公开接口。"""
import json, re, sys, time, urllib.parse, urllib.request, urllib.error
from datetime import datetime, timezone

UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36'
NAME_KEYS = ['name','title','goods_name','goodsName','product_name','goods_title']
ID_KEYS = ['goods_key','goods_no','goodsNo','key','no','goods_id','id','goodsId']
PRICE_KEYS = ['price','sale_price','sell_price','amount','money','goods_price','min_price']

def req(url, data=None, form=False, referer=''):
    headers = {'User-Agent': UA, 'Accept': 'application/json,text/plain,*/*', 'Accept-Language': 'zh-CN,zh;q=0.9'}
    if referer:
        headers['Referer'] = referer
        headers['Origin'] = urllib.parse.urlparse(referer).scheme + '://' + urllib.parse.urlparse(referer).netloc
    body = None
    if data is not None:
        if form:
            body = urllib.parse.urlencode(data).encode()
            headers['Content-Type'] = 'application/x-www-form-urlencoded'
        else:
            body = json.dumps(data).encode()
            headers['Content-Type'] = 'application/json'
    r = urllib.request.Request(url, data=body, headers=headers, method='POST' if data is not None else 'GET')
    try:
        with urllib.request.urlopen(r, timeout=25) as resp:
            return resp.status, resp.read().decode('utf-8', 'ignore')
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode('utf-8', 'ignore')
    except Exception as e:
        return 0, str(e)

def pick(o, keys):
    for k in keys:
        v = o.get(k)
        if v not in (None, ''):
            return v
    return ''

def extract(data, depth=0):
    if depth > 6:
        return []
    if isinstance(data, list):
        objs = [x for x in data if isinstance(x, dict) and pick(x, NAME_KEYS)]
        if objs:
            return objs
        best = []
        for x in data:
            r = extract(x, depth + 1)
            if len(r) > len(best):
                best = r
        return best
    if isinstance(data, dict):
        best = []
        for v in data.values():
            r = extract(v, depth + 1)
            if len(r) > len(best):
                best = r
        return best
    return []

def norm(rows, shop, origin, path):
    out = []
    for o in rows:
        name = str(pick(o, NAME_KEYS)).strip()
        if not name:
            continue
        link = str(pick(o, ['url','link','href']) or '')
        gid = pick(o, ID_KEYS)
        if '/item/' in link or '/goods/' in link:
            url = link if link.startswith('http') else origin + link
        elif gid != '':
            url = origin + path + urllib.parse.quote(str(gid))
        else:
            continue
        try:
            price = round(float(pick(o, PRICE_KEYS)), 2)
        except Exception:
            price = None
        out.append([name, price, url, shop])
    return out

def fetch_shop(shop, apis, variants, origin, path, referer):
    for api in apis:
        for vi, make in enumerate(variants):
            seen, items, ok = set(), [], False
            for page in range(1, 81):
                data, form, is_get = make(page)
                url = api + ('?' + urllib.parse.urlencode(data) if is_get else '')
                status, text = req(url, None if is_get else data, form, referer)
                try:
                    rows = norm(extract(json.loads(text)), shop, origin, path)
                except Exception:
                    rows = []
                if page == 1:
                    print(shop, api, 'variant', vi, 'status', status, 'rows', len(rows), text[:120].replace('\n', ' '), flush=True)
                if not rows:
                    break
                ok = True
                new = 0
                for it in rows:
                    k = it[0] + '|' + it[2]
                    if k not in seen:
                        seen.add(k); items.append(it); new += 1
                if new == 0:
                    break
                time.sleep(0.15)
            if ok and len(items) >= 20:
                print(shop, 'api total', len(items), flush=True)
                return items
    return []

def chain_browser():
    try:
        from playwright.sync_api import sync_playwright
    except Exception as e:
        print('playwright unavailable', e, flush=True)
        return []
    import random
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=False, args=['--no-sandbox', '--disable-blink-features=AutomationControlled'])
            ctx = browser.new_context(user_agent=UA, locale='zh-CN', viewport={'width': 1280, 'height': 900})
            page = ctx.new_page()
            page.add_init_script("Object.defineProperty(navigator,'webdriver',{get:()=>undefined})")
            page.goto('https://wzyp.cn/shop/DW68ZEA2', wait_until='domcontentloaded', timeout=60000)
            page.wait_for_timeout(3000)
            for attempt in range(8):
                if '滑动验证' not in page.title() and '请按住滑块' not in page.content():
                    break
                print('chain captcha attempt', attempt, page.title(), flush=True)
                box = None
                for sel in ['#nc_1_n1z', '.nc_iconfont.btn_slide', '.btn_slide', '[class*=slider] [class*=btn]', '[class*=slide] [class*=btn]']:
                    try:
                        el = page.locator(sel).first
                        if el.count() and el.is_visible():
                            box = el.bounding_box()
                            break
                    except Exception:
                        pass
                if not box:
                    box = page.evaluate("""()=>{const els=[...document.querySelectorAll('*')].filter(e=>e.children.length===0&&e.textContent.includes('请按住滑块'));if(!els.length)return null;const r=els[0].getBoundingClientRect();return {x:r.x,y:r.y,width:44,height:r.height,track:r.width}}""")
                print('slider box', box, flush=True)
                if not box:
                    page.wait_for_timeout(2000)
                    continue
                sx, sy = box['x'] + box['width'] / 2, box['y'] + box['height'] / 2
                dist = box.get('track', 320) - box['width'] + 70
                page.mouse.move(sx, sy)
                page.wait_for_timeout(random.randint(300, 700))
                page.mouse.down()
                page.wait_for_timeout(random.randint(200, 500))
                for i in range(1, 61):
                    t = i / 60
                    ease = t * t * (3 - 2 * t)
                    page.mouse.move(sx + dist * ease + random.uniform(-1.5, 1.5), sy + random.uniform(-2, 2))
                    page.wait_for_timeout(random.randint(25, 90) if i not in (9, 18) else random.randint(250, 450))
                page.mouse.move(sx + dist + 8, sy)
                page.wait_for_timeout(600)
                page.mouse.up()
                page.wait_for_timeout(3500)
            print('chain page title', page.title(), flush=True)
            rows = page.evaluate("""async () => {
              const out=[]; const seen=new Set();
              for(let p=1;p<=40;p++){
                const r=await fetch('/shopApi/Shop/goodsList',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({token:'DW68ZEA2',current:p,pageSize:100,goods_type:'card'})});
                const t=await r.text(); let d; try{d=JSON.parse(t)}catch(e){return {err:t.slice(0,200),rows:out}}
                const list=(d.data&&d.data.list)||d.data||[];
                if(!Array.isArray(list)||!list.length) break;
                let n=0; for(const o of list){const k=o.goods_key||o.id; if(!seen.has(k)){seen.add(k);out.push(o);n++}}
                if(!n) break;
              }
              return {rows:out};
            }""")
            browser.close()
            print('chain browser rows', len(rows.get('rows', [])), rows.get('err', ''), flush=True)
            return norm(rows.get('rows', []), '链动', 'https://wzyp.cn', '/item/')
    except Exception as e:
        print('chain browser failed', repr(e), flush=True)
        return []

def main():
    chain = chain_browser()
    if len(chain) < 20:
        chain = fetch_shop('链动',
            ['https://wzyp.cn/shopApi/Shop/goodsList', 'https://pay.ldxp.cn/shopApi/Shop/goodsList'],
            [lambda p: ({'token': 'DW68ZEA2', 'current': p, 'pageSize': 100, 'goods_type': 'card'}, False, False)],
            'https://wzyp.cn', '/item/', 'https://wzyp.cn/shop/DW68ZEA2')
    shop16688 = fetch_shop('16688',
        ['https://www.16688.com.cn/shopApi/goods/list', 'https://16688.com.cn/shopApi/goods/list'],
        [lambda p: ({'shop_no': 'S229772', 'page': p, 'page_size': 100}, False, False),
         lambda p: ({'shop_no': 'S229772', 'page': p, 'page_size': 100}, True, False),
         lambda p: ({'shop_no': 'S229772', 'current': p, 'pageSize': 100}, False, False)],
        'https://www.16688.com.cn', '/goods/', 'https://www.16688.com.cn/shop/S229772')
    # 任一店抓取失败时保留旧 products.json 中该店数据，避免全量搜索倒退
    old = []
    try:
        with open('products.json', encoding='utf-8') as f:
            old = json.load(f).get('items', [])
    except Exception:
        pass
    if len(chain) < 20:
        chain = [x for x in old if x[3] == '链动']
        print('链动沿用旧数据', len(chain), flush=True)
    if len(shop16688) < 20:
        shop16688 = [x for x in old if x[3] == '16688']
        print('16688沿用旧数据', len(shop16688), flush=True)
    items, seen = [], set()
    for it in chain + shop16688:
        k = it[0] + '|' + it[2]
        if k not in seen:
            seen.add(k); items.append(it)
    items.sort(key=lambda x: (x[1] is None, x[1] or 0))
    print('链动', len(chain), '16688', len(shop16688), '合计', len(items), flush=True)
    for kw in ['team', 'gemini pro']:
        print(kw, sum(1 for x in items if all(w in x[0].lower() for w in kw.split())), flush=True)
    if len(items) < 100:
        print('抓取数量过少，不覆盖 products.json')
        sys.exit(1)
    payload = {'updated': datetime.now(timezone.utc).isoformat(), 'count': len(items),
               'chain': len(chain), 'shop16688': len(shop16688), 'items': items}
    with open('products.json', 'w', encoding='utf-8') as f:
        json.dump(payload, f, ensure_ascii=False, separators=(',', ':'))
    print('已写 products.json', len(items), flush=True)

if __name__ == '__main__':
    main()
