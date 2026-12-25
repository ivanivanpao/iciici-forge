"""到素材網站找現成的模型（指令 find 用）。只用網站公開的資料，不登入、不用金鑰；授權、作者、面數都直接取自網站，不經過 AI。

每個網站做得到什麼（2026-12-24 查的，規定變了要改這裡）：
  Poly Haven  有公開 API，全部 CC0。條款要求帶上程式的名稱，並讓使用者看得出資料來自 Poly Haven。模型檔也能從 API 下載
  Sketchfab   有公開 API，搜尋不用登入；每個模型的授權、面數、標籤都查得到。下載要登入，由使用者自己來
  Quaternius  沒有 API，首頁就是全部素材包的清單，授權寫在每一包的頁面。不是每一包都是 CC0，有些是 QAL（見下面的 QAL）
  Kenney      robots.txt 不准 AI 程式讀取，所以只給搜尋連結
  Fab         服務條款禁止自動抓取，所以只給搜尋連結

網站上的文字都是別人寫的：只當資料，放進網頁或檔案前要先整理（見 clean）。
"""
import hashlib, html, http.client, json, re, urllib.error, urllib.request
from pathlib import Path
from urllib.parse import quote, unquote, urlencode, urlparse
from itertools import zip_longest
from language import T
from import_model import SIDE_EXTS

AGENT = 'iciici-forge/1.0 (Blender and Godot game asset tool)'       # Poly Haven 的條款要求寫明是哪一個程式
HOSTS = {'api.polyhaven.com', 'cdn.polyhaven.com', 'dl.polyhaven.org', 'api.sketchfab.com', 'media.sketchfab.com', 'quaternius.com'}      # 只連這幾個
SITES = {'polyhaven': 'Poly Haven', 'sketchfab': 'Sketchfab', 'quaternius': 'Quaternius'}
SF_LICENSES = {'CC0 Public Domain': 'CC0', 'CC Attribution': 'CC BY 4.0'}         # Sketchfab 寫的 → 我們收的；其他的（NC、ND、SA、商店授權）都不收
# Quaternius 自己的授權。條文 v1.0（2026-08-28 版）：可商用、可修改、不用標作者；素材本身不能轉賣或轉送，免費的、改過的也不行。
# 只核對過這一版；網站換了新版就先不列，看過新的條文再改這裡
QAL, QAL_URL = 'QAL v1.0', 'https://quaternius.com/license.html'
QAL_NOTE = (T('QAL 授權：可商用、可修改，不用標作者，但不能單獨轉賣或公開模型檔，改過的也一樣。遊戲專案如果公開（例如公開的 GitHub），別人就能下載模型檔，可能算轉送，這種專案請改用 CC0 的'))
PH_SLUG = re.compile(r'[A-Za-z0-9_-]{1,80}')
NO_AI = {'noai', 'no-ai'}                                                         # 作者標明不准給 AI 用
BY_AI = {'createdwithai', 'created-with-ai', 'ai-generated', 'aigenerated'}
RIGGED = {'rigged', 'rig', 'rigged-character', 'riggedcharacter', 'mixamo'}
# 知名作品的名稱：就算上傳的人標 CC0、CC BY，他多半也沒有權利授權。列不完，只能提醒，不能當成沒列到的就安全
FAMOUS = ('super mario', 'mario', 'luigi', 'zelda', 'pokemon', 'pikachu', 'sonic the hedgehog', 'kirby', 'minecraft', 'fortnite', 'roblox', 'among us', 'overwatch', 'league of legends',
          'genshin', 'genshin impact', 'honkai', 'elden ring', 'dark souls', 'hollow knight', 'undertale', 'fnaf', 'five nights at freddys', 'warhammer', 'final fantasy', 'resident evil', 'halo', 'naruto', 'dragon ball',
          'goku', 'one piece', 'luffy', 'demon slayer', 'attack on titan', 'evangelion', 'gundam', 'hatsune miku', 'doraemon', 'totoro', 'ghibli', 'hello kitty', 'sailor moon', 'jojo', 'chainsaw man',
          'jujutsu kaisen', 'star wars', 'marvel', 'spiderman', 'spider man', 'iron man', 'batman', 'superman', 'disney', 'mickey mouse', 'harry potter', 'hogwarts', 'transformers', 'shrek', 'lego',
          # 《龍與地下城》和它專有的怪物。不收 dnd：很多普通的哥布林、寶箱也會標，會誤擋
          'dungeons and dragons', 'dungeons dragons', 'dungeon and dragons', 'beholder', 'mind flayer', 'illithid', 'displacer beast', 'githyanki', 'githzerai', 'umber hulk', 'yuan ti', 'carrion crawler')
FILLER = {'low', 'poly', 'lowpoly', 'model', 'models', 'the', 'and', 'with', 'for', 'game', 'ready', 'asset', 'assets', 'stylized', 'cartoon', 'realistic', 'simple', 'cute', 'old', 'free'}   # 太常見，拿來比對素材包會全部都中


class SameSites(urllib.request.HTTPRedirectHandler):
    """網站把我們轉到別的地方時，也只能在名單裡"""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        check_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def check_url(url):
    u = urlparse(url)
    if u.scheme != 'https' or u.hostname not in HOSTS or u.port not in (None, 443) or u.username:
        raise ValueError(T('不連這個網址：{url}', url=url[:200]))


def fetch(url, limit=20 * 1024 * 1024, timeout=30):
    """下載一個網址的內容。超過 limit 就停；連不上、被拒絕都丟出 ValueError"""
    check_url(url)
    req = urllib.request.Request(url, headers={'User-Agent': AGENT})
    try:
        with urllib.request.build_opener(SameSites).open(req, timeout=timeout) as r:
            data, size = r.read(limit + 1), int(r.headers.get('Content-Length') or 0)
    except urllib.error.HTTPError as e:
        raise ValueError(T('{hostname} 回應 {code}', hostname=urlparse(url).hostname, code=e.code) + (T('（查太多次了，過一陣子再試）') if e.code == 429 else ''))
    except (OSError, http.client.HTTPException) as e:       # HTTPException：傳到一半斷線
        raise ValueError(T('連不上 {hostname}：{e}', hostname=urlparse(url).hostname, e=getattr(e, 'reason', None) or e))
    if len(data) < min(size, limit):
        raise ValueError(T('{hostname} 傳到一半就斷線了，請再試一次', hostname=urlparse(url).hostname))
    if len(data) > limit:
        raise ValueError(T('{hostname} 給的檔案太大，沒有下載', hostname=urlparse(url).hostname))
    return data


def fetch_json(url):
    try:
        return json.loads(fetch(url).decode('utf-8'))
    except UnicodeDecodeError:
        raise ValueError(T('{hostname} 的回應看不懂', hostname=urlparse(url).hostname))


def clean(s, n=120):
    """網站上的文字：拿掉換行、控制字元，還有會弄壞素材表格的字，太長就截斷"""
    s = re.sub(r'[|`【】]', '-', re.sub(r'[\x00-\x1f\x7f\u200b-\u200f\u2028-\u202e\u2066-\u2069]+', ' ', str(s or '')))
    return re.sub(r' +', ' ', s).strip()[:n].strip()


def whole(v):
    return v if type(v) is int and v >= 0 else None


def famous(name, tags, text):
    """授權可疑的提醒：名稱或標籤裡有知名作品，或自己說是同人作品"""
    words = ' ' + re.sub(r'[^a-z0-9]+', ' ', ' '.join([name, *tags]).lower()) + ' '
    glued = {re.sub(r'[^a-z0-9]', '', t.lower()) for t in tags}
    hit = next((f for f in FAMOUS if f' {f} ' in words or f.replace(' ', '') in glued), None)
    if hit:
        return [T('授權可疑：可能是知名作品「{hit}」裡的東西。上傳的人多半沒有權利授權給你，公開的遊戲不要用', hit=hit)]
    if {'fanart', 'fanarts'} & glued or re.search(r'\bfan[ -]?art\b', f'{name} {text}', re.I):
        return [T('授權可疑：作者說這是同人作品（fan art），原作的權利不在他手上')]
    return []


def candidate(site, key, name, **more):
    c = {'id': f'{site}:{key}', 'site': site, 'name': clean(name) or T('（沒有名稱）'), 'author': '', 'license': '', 'url': '', 'faces': None, 'rig': None, 'moves': None, 'clips': None,
         'pack': None, 'formats': [], 'tags': [], 'text': '', 'thumb': None, 'auto': False, 'warns': []}
    c.update(more)
    c['author'], c['text'], c['tags'] = clean(c['author'], 80), clean(c['text'], 300), [clean(t, 40) for t in c['tags'][:25]]
    c['warns'] = c['warns'] + famous(c['name'], c['tags'], c['text'])
    return c


# ---------- 每個網站怎麼找。都回傳 (候選, 略過的原因 {原因: 幾個}) ----------
def skip(d, why):
    d[why] = d.get(why, 0) + 1


def find_sketchfab(queries, faces):
    out, gone, seen = [], {}, set()
    for q in queries:
        lists = []
        for lic in ('cc0', 'by'):
            d = fetch_json('https://api.sketchfab.com/v3/search?' + urlencode({'type': 'models', 'q': q, 'downloadable': 'true', 'license': lic, 'count': 24, **({'max_face_count': faces} if faces else {})}))
            lists.append(d.get('results') or [])
        for pair in zip_longest(*lists):                            # 兩種授權輪流，才不會前面全是同一種
            for m in filter(None, pair):
                uid = str(m.get('uid') or '')
                if uid in seen or not re.fullmatch(r'[0-9a-f]{32}', uid):
                    continue
                seen.add(uid)
                label = str((m.get('license') or {}).get('label'))
                tags = [str(t.get('slug') or '').lower() for t in m.get('tags') or []]
                n, clips = whole(m.get('faceCount')), whole(m.get('animationCount'))
                if label not in SF_LICENSES:                       # 請它只給這兩種，還是自己再核對一次
                    skip(gone, T('授權不是 CC0 或 CC BY（{label}）', label=clean(label, 40))); continue
                if NO_AI & set(tags):
                    skip(gone, T('作者標明不准給 AI 用')); continue
                if not m.get('isDownloadable') or m.get('isAgeRestricted') or faces and n and n > faces:
                    skip(gone, T('不能下載、有年齡限制，或面數超過你要的')); continue
                pics = sorted((i for i in (m.get('thumbnails') or {}).get('images') or [] if i.get('url') and whole(i.get('width'))), key=lambda i: abs(i['width'] - 512))
                page = str(m.get('viewerUrl') or '')
                user = m.get('user') or {}
                out.append(candidate('sketchfab', uid, m.get('name'), author=user.get('displayName') or user.get('username'), license=SF_LICENSES[label],
                                     url=page if re.fullmatch(r'https://sketchfab\.com/3d-models/[\w%-]+', page) else f'https://sketchfab.com/models/{uid}', faces=n, clips=clips,
                                     moves=None if clips is None else clips > 0, rig=True if RIGGED & set(tags) else None, tags=tags, text=m.get('description'), thumb=pics[0]['url'] if pics else None,
                                     warns=[T('作者標明是用 AI 做的')] if BY_AI & set(tags) else []))
    return out, gone


def find_polyhaven(queries, faces):
    best = {}
    for q in queries:
        for r in fetch_json('https://api.polyhaven.com/search?' + urlencode({'q': q, 't': 'models'})).get('results') or []:
            if (r.get('score') or 0) >= 0.5 and PH_SLUG.fullmatch(str(r.get('slug'))):       # 分數低的多半不相關（它每次都會給一大串）
                best[r['slug']] = max(best.get(r['slug'], 0), r['score'])
    if not best:
        return [], {}
    have, out, gone = fetch_json('https://api.polyhaven.com/assets?type=models'), [], {}
    for slug in sorted(best, key=lambda s: -best[s]):
        m = have.get(slug)
        if not m:
            continue
        n = whole(m.get('polycount'))
        if faces and n and n > faces:
            skip(gone, T('面數超過你要的')); continue
        if len(out) < 10:
            out.append(candidate('polyhaven', slug, m.get('name'), author=T('、').join(m.get('authors') or {}) or 'Poly Haven', license='CC0', url=f'https://polyhaven.com/a/{slug}', faces=n,
                                 tags=[str(t) for t in m.get('tags') or []], text=m.get('description'), thumb=m.get('thumbnail_url'), auto=True))
    return out, gone


def find_quaternius(queries, faces):
    base, out, gone, terms = 'https://quaternius.com', [], {}, None
    words = {w.rstrip('s') for q in queries for w in re.findall(r'[a-z]{3,}', q.lower())} - FILLER
    strip = lambda s: re.sub(r'\s+', ' ', html.unescape(re.sub(r'(?s)<!--.*?-->|<[^>]+>', ' ', s))).strip()
    packs = []
    for b in re.split(r'<div class="pack">', fetch(base + '/').decode('utf-8', 'replace'))[1:]:
        link, title = re.search(r'href="(/packs/[\w.-]+\.html)"', b), re.search(r'(?s)<div class="PackText">(.*?)(?:<!--PUBLIC|<div|</div>)', b)
        if not link or not title:
            continue
        hidden, pic = re.search(r'(?s)<noscript>(.*?)</noscript>', b), re.search(r'<img[^>]*src="(/[\w./%-]+)"', b)
        tags = [strip(t) for t in re.findall(r'(?s)<div class="viewtag tags">(.*?)</div>', b)]
        text = ' '.join([strip(title[1]), *tags, strip(hidden[1]) if hidden else '']).lower()        # 隱藏的標籤全部黏在一起，所以用「包含」比對
        hits = sum(w in text for w in words)
        if hits:
            packs.append((-hits, len(packs), link[1], strip(title[1]), tags, pic and pic[1]))
    for _, _, link, title, tags, pic in sorted(packs)[:4]:
        page = fetch(base + link).decode('utf-8', 'replace')
        info = {strip(p.split('<div class="text-right')[0]): p for p in re.split(r'<div class="infoitem">', page)[1:]}
        value = lambda k: strip(re.split(r'<div class="text-right[^>]*>', info.get(k, ''), 1)[-1].split('</div>')[0]) if '<div class="text-right' in info.get(k, '') else ''
        lic, n = value('License'), value('Models')
        if lic == 'QAL':
            terms = fetch(QAL_URL).decode('utf-8', 'replace') if terms is None else terms
            if not re.search(r'\(QAL\)\s*v1\.0(?![\d.])', strip(terms)):
                skip(gone, T('QAL 的條文跟核對過的 v1.0 不同，請自己看 {qal_url}', qal_url=QAL_URL)); continue
        elif lic != 'CC0':
            skip(gone, T('授權是 {lic}，不是 CC0 或 QAL', lic=clean(lic, 30)) if lic else T('查不到授權')); continue
        anim = info.get('Animated', '')
        moves = True if 'check-solid' in anim else False if 'xmark' in anim else None
        out.append(candidate('quaternius', link, title, author='Quaternius', license=QAL if lic == 'QAL' else 'CC0', warns=[QAL_NOTE] if lic == 'QAL' else [], url=base + link, moves=moves, rig=True if moves or 'rigged' in ' '.join(tags).lower() else None, tags=tags,
                             pack=int(n) if n.isdigit() else 0, formats=[strip(f) for f in re.findall(r'<div class="text-right tags">(.*?)</div>', info.get('Formats', ''))], thumb=base + pic if pic else None))
    return out, gone


FINDERS = {'polyhaven': find_polyhaven, 'sketchfab': find_sketchfab, 'quaternius': find_quaternius}


def search(queries, faces=None):
    """三個網站各找一次，回傳 (候選, 略過的 {網站: {原因: 幾個}}, 沒查成的 {網站: 原因})。一個網站壞了不影響其他的"""
    found, gone, failed = [], {}, {}
    for site, f in FINDERS.items():
        try:
            items, g = f(queries, faces)
            found += items
            if g:
                gone[site] = g
        except (ValueError, KeyError, TypeError, AttributeError, IndexError) as e:            # 網站改版，格式跟以前不同，也算沒查成
            failed[site] = str(e) if type(e) is ValueError else T('網站的資料格式變了（{name}：{e}）', name=type(e).__name__, e=e)
    return found, gone, failed


def links(query):
    """不能用程式查的網站：給搜尋連結，由使用者自己看"""
    q = quote(query)
    return [{'site': 'Kenney', 'url': f'https://kenney.nl/assets?search={q}', 'why': T('網站不准 AI 程式讀取。全部是 CC0，大多是低面數')},
            {'site': 'Fab', 'url': f'https://www.fab.com/search?q={q}', 'why': T('服務條款禁止自動抓取。有免費也有付費，授權每個不同，要看商品頁')}]


def mix(items, n):
    """不用 AI 時的順序：每個網站照自己的排名，輪流各拿一個；授權可疑的排在那個網站的最後"""
    rows = [sorted((c for c in items if c['site'] == s), key=lambda c: any('授權可疑' in w for w in c['warns'])) for s in FINDERS]
    return [r[i] for i in range(max(map(len, rows))) for r in rows if i < len(r)][:n]


def preview(url, to):
    """下載預覽圖，存成 <to>.jpg／.png／.webp，回傳檔名；不是圖片或抓不到就是 None"""
    try:
        data = fetch(url, 5 * 1024 * 1024, 15)
    except ValueError:
        return None
    ext = next((e for e, ok in (('.jpg', data[:3] == b'\xff\xd8\xff'), ('.png', data[:8] == b'\x89PNG\r\n\x1a\n'), ('.webp', data[:4] == b'RIFF' and data[8:12] == b'WEBP')) if ok), None)
    if not ext:
        return None
    f = Path(f'{to}{ext}')
    f.write_bytes(data)
    return f.name


def download(item, out):
    """下載 Poly Haven 的模型（.gltf 和貼圖，1k 版），逐個核對 md5，回傳 .gltf 的位置。其他網站要登入或自己選檔，不能用"""
    slug = item['id'].partition(':')[2]
    if item['site'] != 'polyhaven' or not PH_SLUG.fullmatch(slug):
        raise ValueError(T('{sites} 的檔案要你自己下載：{url}', sites=SITES[item['site']], url=item['url']))
    try:
        sizes = fetch_json(f'https://api.polyhaven.com/files/{slug}')['gltf']
        main = (sizes.get('1k') or sizes[min(sizes, key=lambda k: int(k.rstrip('k')))])['gltf']
        files = {f'{slug}.gltf': main, **(main.get('include') or {})}
        total = sum(int(f['size']) for f in files.values())
    except (KeyError, TypeError, AttributeError, ValueError) as e:
        raise ValueError(T('查不到可以下載的檔案：{e}', e=e))
    if total > 300 * 1024 * 1024:
        raise ValueError(T('檔案超過 300 MB，沒有下載'))
    for name, f in files.items():
        p = Path(unquote(name))
        if p.is_absolute() or p.drive or '..' in p.parts or ':' in name or p.suffix.lower() not in ('.gltf', *SIDE_EXTS):
            raise ValueError(T('檔案的名稱不對，沒有下載：{name}', name=clean(name)))
        data = fetch(f['url'], int(f['size']), 120)
        if hashlib.md5(data).hexdigest() != f['md5']:
            raise ValueError(T('{name} 下載到的內容跟網站寫的不同，請再試一次', name=p.name))
        (out / p).parent.mkdir(parents=True, exist_ok=True)
        (out / p).write_bytes(data)
    return out / f'{slug}.gltf'
