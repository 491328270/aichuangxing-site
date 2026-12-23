# -*- coding: utf-8 -*-
"""抓两店全量商品生成 products.json，供站内原搜索下拉筛选。
16688 直接 POST 公开接口；链动接口对机房 IP 返回 ESA 验证，
改从 PriceMemo 公开 API 按店名 AI创星 抓两店报价（直达 /item/ 与 /goods/）。"""
import json, sys, time, urllib.parse, urllib.request, urllib.error
from datetime import datetime, timezone

UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36'
NAME_KEYS = ['name','title','goods_name','goodsName','product_name','goods_title','product_title']
ID_KEYS = ['goods_key','goods_no','goodsNo','key','no','goods_id','id','goodsId']
PRICE_KEYS = ['price','sale_price','sell_price','amount','money','goods_price','min_price','lowest_price']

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
        with urllib.request.urlopen(r, timeout=30) as resp:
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

def walk_pm(data, ctx_name='', ctx_shop='', out=None, depth=0):
    if out is None:
        out = []
    if depth > 8:
        return out
    if isinstance(data, list):
        for x in data:
            walk_pm(x, ctx_name, ctx_shop, out, depth + 1)
        return out
    if isinstance(data, dict):
        name = str(pick(data, NAME_KEYS) or ctx_name)
        shop_name = str(pick(data, ['shop_name','shop','seller','merchant','store_name']) or ctx_shop)
        if isinstance(pick(data, ['shop','seller','merchant']), dict):
            shop_name = str(pick(pick(data, ['shop','seller','merchant']), ['name','title']) or shop_name)
        for k in ['url','link','href','buy_url','product_url','item_url','goods_url','source_url']:
            link = str(data.get(k) or '')
            if ('wzyp.cn/item/' in link or '16688.com.cn/goods/' in link) and name:
                if 'AI创星' in shop_name or 'AI创星' in name or not shop_name:
                    try:
                        price = round(float(pick(data, PRICE_KEYS)), 2)
                    except Exception:
                        price = None
                    shop = '链动' if 'wzyp.cn' in link else '16688'
                    out.append([name.strip(), price, link.split('?')[0], shop])
        for v in data.values():
            if isinstance(v, (dict, list)):
                walk_pm(v, name, shop_name, out, depth + 1)
    return out

def pricememo():
    items, seen = [], set()
    def add(rows):
        n = 0
        for it in rows:
            k = it[0] + '|' + it[2]
            if k not in seen:
                seen.add(k); items.append(it); n += 1
        return n
    # 1) catalog/groups 按店名搜索分页
    bases = [
        'https://ai.pricememo.cn/api/v1/catalog/groups?q=' + urllib.parse.quote('AI创星') + '&limit=100&offset={}',
        'https://ai.pricememo.cn/api/v1/catalog/groups?q=' + urllib.parse.quote('AI创星') + '&page_size=100&page={}',
        'https://ai.pricememo.cn/api/v1/catalog/groups?search=' + urllib.parse.quote('AI创星') + '&limit=100&offset={}', 'https://ai.pricememo.cn/api/v1/catalog/groups?q=' + urllib.parse.quote('代理码1122') + '&limit=100&offset={}', 'https://ai.pricememo.cn/api/v1/catalog/groups?q=' + urllib.parse.quote('AI创星【代理码1122】') + '&limit=100&offset={}',
    ]
    for base in bases:
        got = 0
        for i in range(40):
            off = i * 100 if 'offset=' in base else i + 1
            status, text = req(base.format(off), None, False, 'https://ai.pricememo.cn/products')
            try:
                rows = walk_pm(json.loads(text))
            except Exception:
                rows = []
            if i == 0:
                print('pricememo', base, status, 'rows', len(rows), text[:160].replace('\n', ' '), flush=True)
            n = add(rows); got += n
            if n == 0:
                break
            time.sleep(0.2)
        print('pricememo base got', got, 'total', len(items), flush=True)
        if got >= 3000:
            break
    # 2) latest.json -> catalog_url 快照
    if len(items) < 4000:
        status, text = req('https://ai.pricememo.cn/data/latest.json')
        print('pricememo latest', status, text[:200].replace('\n', ' '), flush=True)
        try:
            meta = json.loads(text)
            for key in ['catalog_url', 'snapshot_url']:
                if meta.get(key):
                    s2, t2 = req(meta[key])
                    try:
                        rows = walk_pm(json.loads(t2))
                    except Exception:
                        rows = []
                    print('pricememo', key, s2, 'rows', len(rows), 'new', add(rows), flush=True)
        except Exception as e:
            print('pricememo latest failed', repr(e), flush=True)
    print('pricememo total', len(items), 'chain', sum(1 for x in items if x[3] == '链动'), '16688', sum(1 for x in items if x[3] == '16688'), flush=True)
    return items

def main():
    shop16688 = fetch_shop('16688',
        ['https://www.16688.com.cn/shopApi/goods/list', 'https://16688.com.cn/shopApi/goods/list'],
        [lambda p: ({'shop_no': 'S229772', 'page': p, 'page_size': 100}, False, False),
         lambda p: ({'shop_no': 'S229772', 'page': p, 'page_size': 100}, True, False)],
        'https://www.16688.com.cn', '/goods/', 'https://www.16688.com.cn/shop/S229772')
    pm = pricememo()
    chain = [x for x in pm if x[3] == '链动']
    if len(shop16688) < 20:
        shop16688 = [x for x in pm if x[3] == '16688']
    else:
        have = {x[2] for x in shop16688}
        shop16688 += [x for x in pm if x[3] == '16688' and x[2] not in have]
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
