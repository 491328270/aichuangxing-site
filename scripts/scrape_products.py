# -*- coding: utf-8 -*-
"""抓两店有货商品生成 products.json，供站内原搜索下拉筛选。
16688 直接 POST 公开接口并按库存字段过滤售罄；链动接口对机房 IP 返回 ESA 验证，
改从 PriceMemo 公开 API（in_stock=1）按店名抓两店有货报价，直达 /item/ 与 /goods/。"""
import json, re, sys, time, urllib.parse, urllib.request, urllib.error
from datetime import datetime, timezone

UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36'
NAME_KEYS = ['original_name','name','title','goods_name','goodsName','product_name','goods_title','product_title']
ID_KEYS = ['goods_key','goods_no','goodsNo','key','no','goods_id','id','goodsId']
PRICE_KEYS = ['price','sale_price','sell_price','amount','money','goods_price','min_price','lowest_price']
STOCK_KEYS = ['stock','stock_num','stock_count','inventory','goods_stock','remain_stock','stock_quantity']
OFF_KEYS = ['is_on_sale','on_sale','is_sale','is_sell','sale_status','status','state']
URL_RE = re.compile(r'^https://(wzyp\.cn/item/[A-Za-z0-9_-]+|www\.16688\.com\.cn/goods/[A-Za-z0-9_-]+)')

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
            return resp.status, resp.read().decode('utf-8','ignore')
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode('utf-8','ignore')
    except Exception as e:
        return 0, str(e)

def pick(o, keys):
    for k in keys:
        v = o.get(k)
        if v not in (None,''):
            return v
    return ''

def sold_out(o):
    for k in STOCK_KEYS:
        v = o.get(k)
        if isinstance(v,(int,float)) and v <= 0:
            return True
        if isinstance(v,str) and v.strip() in ('0','0.0'):
            return True
    if o.get('in_stock') is False:
        return True
    ss = str(o.get('stock_status') or '').lower()
    if ss and ss not in ('in_stock','instock','on_sale','available','normal'):
        return True
    return False

def extract(data, depth=0):
    if depth > 6:
        return []
    if isinstance(data, list):
        objs = [x for x in data if isinstance(x, dict) and pick(x, NAME_KEYS)]
        if objs:
            return objs
        best = []
        for x in data:
            r = extract(x, depth+1)
            if len(r) > len(best):
                best = r
        return best
    if isinstance(data, dict):
        best = []
        for v in data.values():
            r = extract(v, depth+1)
            if len(r) > len(best):
                best = r
        return best
    return []

def fetch_shop(url, payload_fn, referer, shop, item_tpl, max_page=60):
    out, seen = [], set()
    for page in range(1, max_page+1):
        st, txt = req(url, payload_fn(page), referer=referer); st, txt = (st, txt) if st == 200 else req(url.replace('www.',''), payload_fn(page), form=True, referer=referer); st, txt = (st, txt) if st == 200 else req(url, payload_fn(page), form=True, referer=referer)
        print(shop, 'page', page, 'status', st, 'len', len(txt), txt[:120].replace(chr(10),' '))
        if st != 200:
            break
        try:
            data = json.loads(txt)
        except Exception:
            break
        rows = extract(data)
        if page == 1 and rows:
            print(shop, 'sample keys', sorted(rows[0].keys()))
            print(shop, 'sample stock fields', {k: rows[0].get(k) for k in STOCK_KEYS+OFF_KEYS if k in rows[0]})
        if not rows:
            break
        new = 0
        for o in rows:
            if sold_out(o):
                continue
            gid = str(pick(o, ID_KEYS)).strip()
            name = str(pick(o, NAME_KEYS)).strip()
            price = pick(o, PRICE_KEYS)
            try:
                price = round(float(price), 2)
            except Exception:
                price = None
            if not gid or not name:
                continue
            u = item_tpl.format(gid)
            if u in seen or not URL_RE.match(u):
                continue
            seen.add(u); new += 1
            out.append([name, price, u, shop])
        print(shop, 'page', page, 'rows', len(rows), 'new in-stock', new, 'total', len(out))
        if len(rows) < 50 or new == 0 and page > 3:
            if len(rows) < 50:
                break
        time.sleep(0.3)
    return out

def walk_pm(o, out, seen, name='', price=None):
    if isinstance(o, dict):
        name = str(pick(o, ['display_name','group_name']+NAME_KEYS) or name).strip(); price = pick(o, PRICE_KEYS+['price_cny','min_price_cny']) or price; url = ''
        for v in o.values():
            if isinstance(v, str) and URL_RE.match(v):
                url = v; break
        if url and not sold_out(o):
            name = name
            price = price
            try:
                price = round(float(price), 2)
            except Exception:
                price = None
            shop = '链动' if 'wzyp.cn/item/' in url else '16688'
            if name and url not in seen:
                seen.add(url)
                out.append([name, price, url, shop])
        for v in o.values():
            walk_pm(v, out, seen, name, price)
    elif isinstance(o, list):
        for x in o:
            walk_pm(x, out, seen, name, price)

def fetch_pm():
    out, seen = [], set()
    for q in ['AI创星','代理码1122']:
        for off in range(0, 4000, 100):
            url = ('https://ai.pricememo.cn/api/v1/catalog/groups?q=' +
                   urllib.parse.quote(q) + '&limit=100&offset=' + str(off) + '&in_stock=1')
            st, txt = req(url, referer='https://ai.pricememo.cn/')
            print('pricememo', q, off, st, len(txt))
            if st != 200:
                break
            try:
                data = json.loads(txt)
            except Exception:
                break
            before = len(out)
            walk_pm(data, out, seen)
            print('pricememo total', len(out))
            groups = data.get('groups') or data.get('items') or []
            if len(groups) < 100 and len(out) - before < 100:
                if not groups:
                    break
                if len(groups) < 100:
                    break
            time.sleep(0.3)
    return out

def load_old():
    try:
        with open('products.json', encoding='utf-8') as f:
            return json.load(f).get('items', [])
    except Exception:
        return []

def main():
    shop16688 = fetch_shop('https://www.16688.com.cn/shopApi/goods/list',
        lambda p: {'shop_no':'S229772','page':p,'page_size':100},
        'https://www.16688.com.cn/shop/S229772', '16688',
        'https://www.16688.com.cn/goods/{}')
    pm = fetch_pm()
    chain = [x for x in pm if x[3] == '链动']
    pm16688 = [x for x in pm if x[3] == '16688']
    # 16688 直连接口若库存字段不可靠，用比价站有货数据兜底合并（按链接去重）
    seen = {x[2] for x in shop16688}
    for x in pm16688:
        if x[2] not in seen:
            shop16688.append(x); seen.add(x[2])
    old = load_old()
    old_chain = [x for x in old if x[3] == '链动']
    old_16688 = [x for x in old if x[3] == '16688']
    if not chain and old_chain:
        print('chain empty, keep old', len(old_chain))
        chain = old_chain
    if not shop16688 and old_16688:
        print('16688 empty, keep old', len(old_16688))
        shop16688 = old_16688
    items = chain + shop16688
    items = [x for x in items if URL_RE.match(x[2])]
    data = {'updated': datetime.now(timezone.utc).isoformat(),
            'count': len(items), 'chain': len(chain), 'shop16688': len(shop16688),
            'items': items}
    with open('products.json','w',encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, separators=(',',':'))
    print('DONE count', len(items), 'chain', len(chain), 'shop16688', len(shop16688))

if __name__ == '__main__':
    main()
