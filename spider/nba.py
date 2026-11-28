# -*- coding: utf-8 -*-
"""Public CCTV NBA catalogue; direct official HLS only. No stream rewriting."""
import json
import re
import time
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit, urlencode
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:
        pass

CATALOG = 'https://sports.cctv.com/nba/videos/'
VIDEO_API = 'https://vdn.apps.cntv.cn/api/getHttpVideoInfo.do'
HEADERS = {'User-Agent': 'Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36', 'Referer': CATALOG}
DEFAULT_INDEX = 'https://raw.githubusercontent.com/dustweb/nba-tvbox/main/data/index.json'
PAGE = 24
CLASSES = [('all', '最新NBA视频'), ('replay', '完整录像'), ('long', '长时比赛（待核验）'), ('candidate', '比赛录像（待核验）'), ('highlight', '集锦与比赛回顾'), ('top', '五佳球／十佳球'), ('other', '其他NBA视频')]


def official_page(url):
    p = urlsplit(url)
    return p.scheme == 'https' and p.hostname in ('sports.cctv.com', 'tv.cctv.com', 'sports.cctv.cn', 'tv.cctv.cn') and bool(re.search(r'/20\d{2}/\d{2}/\d{2}/VIDE[^/]+\.shtml$', p.path))


def fetch(url):
    with urlopen(Request(url, headers=HEADERS), timeout=15) as r:
        body = r.read(8 * 1024 * 1024 + 1)
        if len(body) > 8 * 1024 * 1024:
            raise ValueError('Response too large')
        return body.decode(r.headers.get_content_charset() or 'utf-8', errors='replace')


def duration_seconds(value):
    if isinstance(value, bool) or value is None:
        return 0
    try:
        if ':' in str(value):
            n = 0
            for x in str(value).split(':'):
                n = n * 60 + int(x)
            return max(n, 0)
        return max(int(float(value)), 0)
    except (TypeError, ValueError, OverflowError):
        return 0


def metadata_duration(data):
    """Read known duration fields only; all values here are seconds."""
    if not isinstance(data, dict):
        return 0
    video = data.get('video')
    payload = data.get('data')
    for obj in (data, video, payload, payload.get('video') if isinstance(payload, dict) else None):
        if not isinstance(obj, dict):
            continue
        for key in ('totalLength', 'duration', 'total_length'):
            n = duration_seconds(obj.get(key))
            if 0 < n <= 24 * 3600:
                return n
    return 0


def category(title, seconds=0):
    if re.search(r'五佳球|十佳球|[5５1１][0０]?佳球', title):
        return 'top'
    if re.search(r'集锦|回顾|精彩|综述|高光|片段|采访|战报', title):
        return 'highlight'
    if re.search(r'VS|vs|Vs|对阵|全场录像|完整回放', title):
        if seconds >= 70 * 60 and re.search(r'全场录像|完整回放|全场回放', title):
            return 'replay'
        if seconds >= 70 * 60 and re.search(r'NBA杯|常规赛|季后赛|总决赛|全明星|季前赛', title):
            return 'long'
        return 'candidate'
    return 'other'


def display_name(title):
    t = re.sub(r'^\s*\[NBA\]\s*', '', title).strip()
    match = re.match(r'^(.{1,35}?(?:VS|vs|Vs|对阵)\s*[^：:，,。！! ]{1,16})(?:\s|$|[：:，,。！!])', t)
    if match:
        suffix = '｜集锦' if '集锦' in t else '｜比赛回顾' if '回顾' in t else ''
        return match.group(1).strip() + suffix
    if re.search(r'战胜|大胜|逆转|绝杀|首败|终结|击败|空砍|力克|险胜|完胜', t):
        return 'NBA赛后视频（隐藏赛果标题）'
    return re.sub(r'(?<!\d)\d{2,3}\s*[-:：]\s*\d{2,3}(?!\d)', '比分已隐藏', t)


class Links(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links = []
        self.current = None
    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if tag == 'a':
            self.current = [urljoin(CATALOG, d.get('href') or ''), d.get('title') or '', [], '']
        elif tag == 'img' and self.current:
            self.current[3] = d.get('data-src') or d.get('data-original') or d.get('src') or ''
    def handle_data(self, data):
        if self.current:
            self.current[2].append(data)
    def handle_endtag(self, tag):
        if tag == 'a' and self.current:
            u, title, chunks, image = self.current
            text = ' '.join(''.join(chunks).split())
            if not re.match(r'^\[NBA\]', text, re.I):
                text = title.strip() or text
            if official_page(u) and re.match(r'^\[NBA\]', text, re.I):
                self.links.append((u, text, image))
            self.current = None


def parse_catalog(html):
    parser = Links(); parser.feed(html)
    seen = set(); items = []
    for url, title, img in parser.links:
        if url in seen:
            continue
        seen.add(url)
        day = re.search(r'/(20\d{2})/(\d{2})/(\d{2})/', url)
        d = '-'.join(day.groups()) if day else ''
        items.append({'url': url, 'title': title, 'date': d, 'image': urljoin(CATALOG, img) if img else '', 'kind': category(title), 'duration': 0})
    return items


def extract_guid(html):
    m = re.search(r'''(?:\b(?:var\s+)?(?:guid|pid)\s*=\s*|["'](?:guid|pid)["']\s*:\s*)["']([0-9a-fA-F]{32})["']''', html, re.I)
    if not m:
        raise ValueError('未找到央视视频GUID')
    return m.group(1)


def info(url):
    if not official_page(url):
        raise ValueError('仅接受央视公开视频页面')
    pid = extract_guid(fetch(url))
    data = json.loads(fetch(VIDEO_API + '?' + urlencode({'pid': pid})))
    if not isinstance(data, dict) or str(data.get('status')) != '001':
        raise ValueError('央视接口未返回可用视频状态')
    return data


def hls(data):
    # No guessed bitrate URL, external parser, or entitlement bypass.
    video = data.get('video') if isinstance(data.get('video'), dict) else {}
    payload = data.get('data') if isinstance(data.get('data'), dict) else {}
    url = str(data.get('hls_url') or video.get('hls_url') or payload.get('hls_url') or '').strip()
    p = urlsplit(url)
    if p.scheme not in ('https', 'http') or not p.hostname or not re.search(r'\.m3u8(?:$|\?)', url, re.I):
        raise ValueError('未返回官方HLS清单')
    return url


def check_manifest(url, limit=2):
    """Inspect one public HLS playlist and at most one advertised variant.
    No media segments are downloaded; availability is not a playback guarantee.
    """
    current = url
    for _ in range(limit):
        body = fetch(current)
        if not body.lstrip('\ufeff \r\n\t').startswith('#EXTM3U'):
            raise ValueError('官方地址未返回HLS清单')
        lines = [line.strip() for line in body.splitlines() if line.strip()]
        durations = []
        for line in lines:
            if line.startswith('#EXTINF:'):
                try:
                    n = float(line.split(':', 1)[1].split(',', 1)[0])
                    if 0 < n < 86400:
                        durations.append(n)
                except ValueError:
                    pass
        if durations:
            return {'manifest': 'ok', 'duration': int(sum(durations)) if '#EXT-X-ENDLIST' in lines else 0}
        variant = next((lines[i+1] for i, line in enumerate(lines[:-1]) if line.startswith('#EXT-X-STREAM-INF:') and not lines[i+1].startswith('#')), '')
        if not variant:
            raise ValueError('HLS清单没有可用分片或子清单')
        current = urljoin(current, variant)
        if urlsplit(current).scheme not in ('http', 'https'):
            raise ValueError('不支持的HLS清单协议')
    raise ValueError('HLS子清单层级超过探测上限')


def failure_code(exc):
    if isinstance(exc, HTTPError):
        return 'http_' + str(exc.code)
    if isinstance(exc, URLError):
        return 'network_error'
    if isinstance(exc, TimeoutError):
        return 'timeout'
    if isinstance(exc, json.JSONDecodeError):
        return 'invalid_json'
    return 'unavailable'


def card(item):
    kind = dict(CLASSES).get(item.get('kind'), 'NBA视频')
    remarks = (item.get('date', '') + ' ' + kind).strip()
    if item.get('duration', 0): remarks += '｜%d分钟' % (item['duration']//60)
    if item.get('probe_status') == 'manifest_ok': remarks += '｜清单正常'
    return {'vod_id': item['url'], 'vod_name': display_name(item['title']), 'vod_pic': item.get('image', ''), 'vod_remarks': remarks}


def paged(items, pg):
    p = max(1, int(pg or 1)); count = len(items)
    return {'list': [card(i) for i in items[(p-1)*PAGE:p*PAGE]], 'page': p, 'pagecount': max(1, (count+PAGE-1)//PAGE), 'limit': PAGE, 'total': count}


class Spider(BaseSpider):
    def __init__(self):
        super().__init__(); self._items = []; self._ts = 0; self.index_url = DEFAULT_INDEX; self.offline_only = False
    def getName(self): return 'NBA央视体育'
    def init(self, extend=''):
        try:
            cfg = json.loads(extend) if isinstance(extend, str) else (extend or {})
            self.index_url = str(cfg.get('index_url') or DEFAULT_INDEX)
            self.offline_only = bool(cfg.get('offline_only', False))
        except (ValueError, TypeError, AttributeError):
            self.index_url = DEFAULT_INDEX
            self.offline_only = False
    def getDependence(self): return []
    def items(self):
        if self._items and time.monotonic() - self._ts < 300:
            return self._items
        live, saved = [], []
        if self.index_url:
            try:
                saved = json.loads(fetch(self.index_url)).get('items', [])
                saved = [x for x in saved if isinstance(x, dict) and official_page(x.get('url', '')) and isinstance(x.get('title'), str)]
            except Exception as exc:
                print('NBA index:', str(exc))
        try:
            if not self.offline_only:
                live = parse_catalog(fetch(CATALOG))
        except Exception as exc:
            print('NBA catalogue:', str(exc))
        merged = {x['url']: x for x in saved}
        for item in live:
            old = merged.get(item['url'])
            if old:
                for key in ('duration', 'probe_status', 'checked_at', 'duration_source', 'failures', 'last_error'):
                    if key in old: item[key] = old[key]
                if not item.get('image'): item['image'] = old.get('image', '')
                item['kind'] = category(item['title'], item.get('duration', 0))
            merged[item['url']] = item
        if merged:
            self._items = sorted(merged.values(), key=lambda x: x.get('date',''), reverse=True)
            self._ts = time.monotonic()
        return self._items
    def homeContent(self, filter):
        return {'class': [{'type_id': k, 'type_name': n} for k,n in CLASSES]}
    def homeVideoContent(self): return paged(self.items(), 1)
    def categoryContent(self, tid, pg, filter, extend):
        return paged([x for x in self.items() if tid == 'all' or x.get('kind') == tid], pg)
    def searchContent(self, key, quick, pg='1'):
        query = str(key).strip().lower().split()
        return paged([x for x in self.items() if all(q in (x['title']+' '+x.get('date','')).lower() for q in query)], pg)
    def detailContent(self, ids):
        results = []
        for url in ids:
            if not official_page(url): continue
            item = next((x for x in self.items() if x['url'] == url), None)
            if not item: continue
            result = card(item)
            try:
                data = info(url)
                duration = metadata_duration(data)
                if duration:
                    item['duration'] = duration; item['kind'] = category(item['title'], duration)
                    result = card(item)
                if data.get('image'): result['vod_pic'] = data['image']
                hls(data)
                result.update({'vod_play_from':'央视官方HLS', 'vod_play_url':'播放$'+url, 'vod_content':'央视网公开节目；比赛时长以实际播放为准。'})
            except Exception as exc:
                print('NBA detail:', str(exc))
                result.update({'vod_content':'暂未取得官方播放地址；请检查网络或在官方网页观看。','vod_play_from':'','vod_play_url':''})
            results.append(result)
        return {'list': results}
    def playerContent(self, flag, id, vipFlags):
        try:
            return {'parse':0, 'url': hls(info(id)), 'header': HEADERS}
        except Exception as exc:
            print('NBA play:', failure_code(exc)); return {'parse':0, 'url':'', 'msg':'央视官方视频接口不可用：'+failure_code(exc)}
    def isVideoFormat(self, url): return bool(re.search(r'\.m3u8(?:$|\?)', url or '', re.I))
    def manualVideoCheck(self): return False
    def localProxy(self, param): return [404, 'text/plain', 'Not supported']
    def destroy(self): pass
