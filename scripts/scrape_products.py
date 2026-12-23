# -*- coding: utf-8 -*-
"""抓两店全量商品生成 products.json，供站内原搜索下拉筛选。"""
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
            seen, items = set(), []
            ok = False
            for page in range(1, 81):
                data, form, is_get = make(page)
                url = api + ('?' + urllib.parse.urlencode(data) if is_get else '')
                status, text = req(url, None if is_get else data, form, referer)
                try:
                    rows = norm(extract(json.loads(text)), shop, origin, path)
                except Exception:
                    rows = []
                if page == 1:
                    print(shop, api, 'variant', vi, 'status', status, 'rows', len(rows), text[:160].replace('\n', ' '), flush=True)
                if not rows:
                    break
                ok = True
                new = 0
                for it in rows:
                    k = it[0] + '|' + it[2]
                    if k not in seen:
                        seen.add(k); items.append(it); new += 1
                print(shop, 'page', page, 'new', new, 'total', len(items), flush=True)
                if new == 0:
                    break
                time.sleep(0.15)
            if ok and len(items) >= 20:
                return items
    return []

def scrape_html(shop, pages, pattern, origin):
    items, seen = [], set()
    for url in pages:
        status, text = req(url, None, False, url)
        print(shop, 'html', url, status, len(text), flush=True)
        for m in re.finditer(pattern, text, re.I | re.S):
            href, inner = m.group(1), re.sub(r'<[^>]+>', ' ', m.group(2))
            inner = re.sub(r'\s+', ' ', inner).strip()
            pm = re.search(r'[¥￥]\s*([0-9]+(?:\.[0-9]+)?)', inner)
            name = re.sub(r'[¥￥]\s*[0-9]+(?:\.[0-9]+)?', '', inner).strip(' -|')
            if len(name) < 3:
                continue
            full = href if href.startswith('http') else origin + href
            if full in seen:
                continue
            seen.add(full)
            items.append([name[:120], float(pm.group(1)) if pm else None, full, shop])
    return items

def main():
    chain = fetch_shop('链动',
        ['https://wzyp.cn/shopApi/Shop/goodsList', 'https://pay.ldxp.cn/shopApi/Shop/goodsList', 'https://www.ldxp.cn/shopApi/Shop/goodsList'],
        [lambda p: ({'token':'DW68ZEA2','current':p,'pageSize':100,'goods_type':'card'}, False, False),
         lambda p: ({'token':'DW68ZEA2','current':p,'pageSize':100}, False, False),
         lambda p: ({'token':'DW68ZEA2','page':p,'page_size':100}, True, False),
         lambda p: ({'token':'DW68ZEA2','current':p,'pageSize':100}, False, True),
         lambda p: ({'token':'DW68ZEA2'}, False, False)],
        'https://wzyp.cn', '/item/', 'https://wzyp.cn/shop/DW68ZEA2')
    if len(chain) < 20:
        chain += scrape_html('链动', ['https://wzyp.cn/shop/DW68ZEA2', 'https://pay.ldxp.cn/shop/DW68ZEA2'],
            r'href=["\']([^"\']*/item/[^"\']+)["\'][^>]*>(.*?)</a>', 'https://wzyp.cn')
    shop16688 = fetch_shop('16688',
        ['https://www.16688.com.cn/shopApi/goods/list', 'https://16688.com.cn/shopApi/goods/list'],
        [lambda p: ({'shop_no':'S229772','page':p,'page_size':100}, False, False),
         lambda p: ({'shop_no':'S229772','page':p,'page_size':100}, True, False),
         lambda p: ({'shop_no':'S229772','current':p,'pageSize':100}, False, False),
         lambda p: ({'shop_no':'S229772','page':p,'limit':100}, False, False),
         lambda p: ({'shop_no':'S229772','page':p,'page_size':100}, False, True),
         lambda p: ({'shop_no':'S229772'}, False, False)],
        'https://www.16688.com.cn', '/goods/', 'https://www.16688.com.cn/shop/S229772')
    if len(shop16688) < 20:
        shop16688 += scrape_html('16688', ['https://www.16688.com.cn/shop/S229772'],
            r'href=["\']([^"\']*/goods/[^"\']+)["\'][^>]*>(.*?)</a>', 'https://www.16688.com.cn')
    items, seen = [], set()
    for it in chain + shop16688:
        k = it[0] + '|' + it[2]
        if k not in seen:
            seen.add(k); items.append(it)
    items.sort(key=lambda x: (x[1] is None, x[1] or 0))
    print('链动', len(chain), '16688', len(shop16688), '合计', len(items))
    for kw in ['team', 'gemini pro']:
        print(kw, sum(1 for x in items if all(w in x[0].lower() for w in kw.split())))
    if len(items) < 100:
        print('抓取数量过少，不覆盖 products.json')
        sys.exit(1)
    payload = {'updated': datetime.now(timezone.utc).isoformat(), 'count': len(items),
               'chain': len(chain), 'shop16688': len(shop16688), 'items': items}
    with open('products.json', 'w', encoding='utf-8') as f:
        json.dump(payload, f, ensure_ascii=False, separators=(',', ':'))
    print('已写 products.json', len(items))

if __name__ == '__main__':
    main()
