# -*- coding: utf-8 -*-
"""Public CCTV NBA catalogue; original HLS and MP4 formats only. No web fallback in native mode."""
import json
import re
import time
import xml.etree.ElementTree as ET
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
DEFAULT_YOUTUBE_INDEX = 'https://raw.githubusercontent.com/dustweb/nba-tvbox/main/data/youtube.json'
YOUTUBE_CHANNEL = 'UCWJ2lWNubArHWmf3FIHbfcQ'
YOUTUBE_FEED = 'https://www.youtube.com/feeds/videos.xml?channel_id=' + YOUTUBE_CHANNEL
OFFICIAL_LINKS = [
    ('cctv', '央视网 NBA 视频目录', 'https://sports.cctv.com/nba/videos/', '中文录像和集锦'),
    ('nba', 'NBA 官方经典比赛', 'https://www.nba.com/watch/list/collection/classic-games', '需按平台要求登录 NBA ID'),
    ('nba_watch', 'NBA 官方视频首页', 'https://www.nba.com/watch/featured', '完整回放依观看权益'),
    ('yangshipin', '央视频官方首页', 'https://www.yangshipin.cn/index.html', '搜索NBA或打开赛事栏目'),
    ('yangshipin_replay', '央视频 NBA 总决赛回看选集', 'https://w.yangshipin.cn/video?type=0&vid=a0000864v3d', '2025/26赛季总决赛G5页面；含G1至G5选集，播放权益待验证'),
    ('yangshipin_tv', '央视频TV官方安装入口', 'https://www.chinaott.com/cpzx/xstphone.html', '官方电视客户端；NBA资源以实际节目为准'),
    ('bili', 'B站 NBA 账号搜索', 'https://search.bilibili.com/upuser?keyword=NBA', '请选择平台认证的NBA官方账号'),
]
TEAMS = [
    ('ATL','老鹰','亚特兰大','hawks','atlanta'), ('BOS','凯尔特人','绿军','celtics','boston'),
    ('BKN','篮网','布鲁克林','nets','brooklyn'), ('CHA','黄蜂','夏洛特','hornets','charlotte'),
    ('CHI','公牛','芝加哥','bulls','chicago'), ('CLE','骑士','克利夫兰','cavaliers','cavs','cleveland'),
    ('DAL','独行侠','小牛','达拉斯','mavericks','mavs','dallas'), ('DEN','掘金','丹佛','nuggets','denver'),
    ('DET','活塞','底特律','pistons','detroit'), ('GSW','勇士','金州','warriors','golden state'),
    ('HOU','火箭','休斯敦','休斯顿','rockets','houston'), ('IND','步行者','印第安纳','pacers','indiana'),
    ('LAC','快船','洛杉矶快船','clippers'), ('LAL','湖人','洛杉矶湖人','lakers'),
    ('MEM','灰熊','孟菲斯','grizzlies','memphis'), ('MIA','热火','迈阿密','heat','miami'),
    ('MIL','雄鹿','密尔沃基','bucks','milwaukee'), ('MIN','森林狼','明尼苏达','timberwolves','wolves','minnesota'),
    ('NOP','鹈鹕','新奥尔良','pelicans','new orleans'), ('NYK','尼克斯','纽约','knicks','new york'),
    ('OKC','雷霆','俄克拉荷马','thunder','oklahoma city'), ('ORL','魔术','奥兰多','magic','orlando'),
    ('PHI','76人','费城','76ers','sixers','philadelphia'), ('PHX','太阳','菲尼克斯','凤凰城','suns','phoenix'),
    ('POR','开拓者','波特兰','trail blazers','blazers','portland'), ('SAC','国王','萨克拉门托','kings','sacramento'),
    ('SAS','马刺','圣安东尼奥','spurs','san antonio'), ('TOR','猛龙','多伦多','raptors','toronto'),
    ('UTA','爵士','犹他','jazz','utah'), ('WAS','奇才','华盛顿','wizards','washington'),
]
PAGE = 24
CLASSES = [('all', '最新NBA视频'), ('replay', '完整录像'), ('long', '长时比赛（待核验）'), ('candidate', '比赛录像（待核验）'), ('highlight', '集锦与比赛回顾'), ('top', '五佳球／十佳球'), ('other', '其他NBA视频')]


def official_page(url):
    if not isinstance(url, str):
        return False
    try:
        p = urlsplit(url)
        return p.scheme == 'https' and not p.username and not p.password and p.port in (None,443) and p.hostname in ('sports.cctv.com', 'tv.cctv.com', 'sports.cctv.cn', 'tv.cctv.cn') and bool(re.fullmatch(r'/20\d{2}/\d{2}/\d{2}/VIDE[A-Za-z0-9]+\.shtml', p.path)) and not p.query and not p.fragment
    except ValueError:
        return False


def team_ids(title):
    result = []
    title = str(title).lower()
    for row in TEAMS:
        for alias in row:
            a = alias.lower()
            if (re.search(r'(?<![a-z0-9])'+re.escape(a)+r'(?![a-z0-9])', title) if a.isascii() else a in title):
                result.append(row[0]); break
    return result


def matches(item, team='', days='', query=''):
    title = item.get('title','')
    ids = team_ids(title)
    if team and team not in ids:
        return False
    if days in ('1','3','7','14','30'):
        today = datetime.now(timezone(timedelta(hours=8))).date()
        cutoff = (today - timedelta(days=int(days)-1)).isoformat()
        if not cutoff <= item.get('date','') <= today.isoformat():
            return False
    haystack = (title + ' ' + item.get('date','') + ' ' + ' '.join(' '.join(row) for row in TEAMS if row[0] in ids)).lower()
    return all(term in haystack for term in str(query).lower().split())


def filter_rows():
    return [
        {'key':'days','name':'发布时间','value':[{'n':'全部','v':''}]+[{'n':('今天' if d==1 else '近%d天'%d),'v':str(d)} for d in (1,3,7,14,30)]},
        {'key':'team','name':'球队','value':[{'n':'全部','v':''}]+[{'n':row[1],'v':row[0]} for row in TEAMS]},
    ]


def youtube_items(xml):
    """Parse NBA's public channel feed; only the verified channel is accepted."""
    ns = {'a':'http://www.w3.org/2005/Atom','yt':'http://www.youtube.com/xml/schemas/2015','media':'http://search.yahoo.com/mrss/'}
    root = ET.fromstring(xml)
    if root.findtext('yt:channelId', namespaces=ns) != YOUTUBE_CHANNEL:
        raise ValueError('Unexpected YouTube channel')
    out = []
    for entry in root.findall('a:entry', ns):
        ident = entry.findtext('yt:videoId', namespaces=ns) or ''
        channel = entry.findtext('yt:channelId', namespaces=ns)
        title = entry.findtext('a:title', namespaces=ns) or ''
        date = (entry.findtext('a:published', namespaces=ns) or '')[:10]
        if channel != YOUTUBE_CHANNEL or not re.fullmatch(r'[A-Za-z0-9_-]{11}',ident) or not title or not re.fullmatch(r'\d{4}-\d{2}-\d{2}',date):
            continue
        if re.search(r'FULL GAME HIGHLIGHTS|GAME RECAP|EXTENDED|NIGHTLY RECAP',title,re.I): kind='highlight'
        elif re.search(r'TOP \d+ PLAYS|TOP PLAYS|TOP DUNKS',title,re.I): kind='top'
        else: kind='other'
        out.append({'id':ident,'url':'https://www.youtube.com/watch?v='+ident,'title':title,'date':date,'kind':kind,'source':'youtube','duration':0})
    return out


def safe_title(item, spoiler=True):
    title = item.get('title','')
    if not spoiler: return title
    ids = team_ids(title)
    teams = [next(row[1] for row in TEAMS if row[0]==ident) for ident in ids]
    kind = item.get('kind')
    if kind in ('replay','long','candidate','highlight','top'):
        label = {'replay':'完整录像','long':'长时比赛','candidate':'比赛录像候选','highlight':'比赛集锦／回顾','top':'精彩进球合集'}[kind]
        if teams: return ' / '.join(teams)+'｜'+label
        return item.get('date','')+' NBA '+label
    if teams: return ' / '.join(teams)+'｜NBA视频'
    return item.get('date','')+' NBA视频（隐藏原标题）'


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
    if p.scheme not in ('https', 'http') or not p.hostname or p.username or p.password or any(c in url for c in '\r\n') or not re.search(r'\.m3u8(?:$|\?)', url, re.I):
        raise ValueError('未返回官方HLS清单')
    return url


MP4_KEYS = ('chapters4','chapters3','chapters2','chapters','lowChapters')


def valid_mp4(url):
    if not isinstance(url,str): return False
    try:
        p=urlsplit(url)
        return p.scheme in ('http','https') and bool(p.hostname) and not p.username and not p.password and not p.fragment and not any(c in url for c in '\r\n') and p.path.lower().endswith('.mp4')
    except ValueError:
        return False


def native_groups(data):
    """Only original URLs explicitly advertised by the public CCTV response.
    Each chapter group is a full ordered sequence, never guessed or joined.
    """
    groups=[]
    if not isinstance(data,dict): return groups
    if 'status' in data and str(data['status'])!='001': return groups
    try:
        groups.append({'key':'hls','name':'央视官方HLS','format':'application/x-mpegURL','urls':[hls(data)]})
    except (ValueError,TypeError):
        pass
    payload=data.get('data') if isinstance(data.get('data'),dict) else {}
    video=data.get('video') if isinstance(data.get('video'),dict) else payload.get('video',{})
    if not isinstance(video,dict): return groups
    seen=set()
    for key in MP4_KEYS:
        parts=video.get(key)
        if not isinstance(parts,list) or not parts or len(parts)>300: continue
        urls=[x.get('url') if isinstance(x,dict) else None for x in parts]
        if not all(valid_mp4(u) for u in urls): continue
        signature=tuple(urls)
        if signature in seen: continue
        seen.add(signature)
        groups.append({'key':key,'name':'央视MP4 '+key+('（分段）' if len(urls)>1 else ''),'format':'video/mp4','urls':urls})
    return groups


def native_playlist(page,groups):
    if not official_page(page): raise ValueError('Invalid video identifier')
    names=[]; sequences=[]
    for group in groups:
        names.append(group['name'])
        if group['key']=='hls':
            sequences.append('播放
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


def card(item, spoiler=True):
    kind = dict(CLASSES).get(item.get('kind'), 'NBA视频')
    remarks = (item.get('date', '') + ' ' + kind).strip()
    if item.get('duration', 0): remarks += '｜%d分钟' % (item['duration']//60)
    if item.get('probe_status') == 'manifest_ok': remarks += '｜云端清单可达'
    elif item.get('last_error') == 'http_403': remarks += '｜云端403'
    return {'vod_id': item['url'], 'vod_name': safe_title(item,spoiler), 'vod_pic': '' if spoiler else item.get('image', ''), 'vod_remarks': remarks}


def page_cards(cards, pg):
    try: p = max(1, int(pg or 1))
    except (TypeError,ValueError): p = 1
    count = len(cards)
    return {'list': cards[(p-1)*PAGE:p*PAGE], 'page': p, 'pagecount': max(1, (count+PAGE-1)//PAGE), 'limit': PAGE, 'total': count}


def paged(items, pg):
    return page_cards([card(i) for i in items],pg)


def web_card(item, spoiler=True):
    result=card(item,spoiler)
    result['action']='cctv:'+item['url']
    result['vod_remarks']+='｜官方网页'
    return result


def youtube_card(item, spoiler=True):
    result=card(item,spoiler)
    result.update({'vod_id':'yt:'+item['id'],'action':'yt:'+item['id'],'vod_remarks':item['date']+'｜NBA官方YouTube网页'})
    return result


def portal_cards(yangshipin=False):
    return [{'vod_id':'portal:'+ident,'vod_name':name,'vod_remarks':remark,'action':'portal:'+ident,'style':{'type':'list'}} for ident,name,url,remark in OFFICIAL_LINKS if not yangshipin or ident.startswith('yangshipin')]


class Spider(BaseSpider):
    def __init__(self):
        super().__init__(); self._items = []; self._ts = 0; self.index_url = DEFAULT_INDEX; self.offline_only = False
        self.mode='direct'; self.spoiler=True; self.youtube_index=DEFAULT_YOUTUBE_INDEX; self._youtube=[]; self._youtube_ts=0
    def getName(self): return '央视频官方回看' if self.mode=='yangshipin' else ('NBA官方网页' if self.mode=='web' else 'NBA央视视频点播')
    def init(self, extend=''):
        try:
            cfg = json.loads(extend) if isinstance(extend, str) else (extend or {})
            self.index_url = str(cfg.get('index_url') or DEFAULT_INDEX)
            self.offline_only = bool(cfg.get('offline_only', False))
            self.mode = cfg.get('mode') if cfg.get('mode') in ('web','yangshipin') else 'direct'
            self.spoiler = cfg.get('spoiler',True) is not False
            self.youtube_index = str(cfg.get('youtube_index') or DEFAULT_YOUTUBE_INDEX)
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
            # Avoid blocking the TV on two requests when the periodically refreshed index is already present.
            if not self.offline_only and not saved:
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
    def youtube(self):
        if self._youtube_ts and time.monotonic()-self._youtube_ts<300: return self._youtube
        try:
            data=json.loads(fetch(self.youtube_index))
            self._youtube=[x for x in data.get('items',[]) if isinstance(x,dict) and re.fullmatch(r'[A-Za-z0-9_-]{11}',str(x.get('id',''))) and x.get('url')=='https://www.youtube.com/watch?v='+x['id'] and isinstance(x.get('title'),str) and isinstance(x.get('date'),str)]
        except Exception:
            pass
        self._youtube_ts=time.monotonic()
        return self._youtube
    def homeContent(self, filter):
        if self.mode=='yangshipin': return {'class':[{'type_id':'portals','type_name':'央视频官方回看入口','type_flag':'1'}]}
        classes=[{'type_id':k,'type_name':n} for k,n in CLASSES]
        if self.mode=='web':
            for c in classes: c['type_flag']='1'
            classes=[{'type_id':'portals','type_name':'官方观看入口','type_flag':'1'},*classes]
        if filter:
            return {'class':classes,'filters':{c['type_id']:filter_rows() for c in classes if c['type_id']!='portals'}}
        return {'class':classes}
    def homeVideoContent(self):
        if self.mode in ('web','yangshipin'): return {'list':portal_cards(self.mode=='yangshipin')}
        records=self.items()
        # Show actual match and highlight cards first, not navigation links.
        priority={'replay':0,'long':0,'candidate':0,'highlight':1,'top':1,'other':2}
        return page_cards([card(x,self.spoiler) for x in sorted(records,key=lambda x:priority.get(x.get('kind'),2))],1)
    def categoryContent(self, tid, pg, filter, extend):
        extend=extend if isinstance(extend,dict) else {}
        team,days=extend.get('team',''),extend.get('days','')
        if self.mode=='yangshipin': return page_cards(portal_cards(True),pg)
        if self.mode=='web' and tid=='portals': return page_cards(portal_cards(),pg)
        selected=[x for x in self.items() if (tid=='all' or x.get('kind')==tid) and matches(x,team,days)]
        return page_cards([(web_card if self.mode=='web' else card)(x,self.spoiler) for x in selected],pg)
    def searchContent(self, key, quick, pg='1'):
        if self.mode=='yangshipin': return page_cards([x for x in portal_cards(True) if str(key).lower() in (x['vod_name']+' '+x['vod_remarks']).lower()],pg)
        cards=[(web_card if self.mode=='web' else card)(x,self.spoiler) for x in self.items() if matches(x,query=key)]
        return page_cards(cards,pg)
    def action(self, action):
        if self.mode not in ('web','yangshipin') or not isinstance(action,str): return {'msg':'当前站源不支持网页操作'}
        if action.startswith('portal:'):
            url=next((url for ident,name,url,remark in OFFICIAL_LINKS if ident==action[7:] and (self.mode!='yangshipin' or ident.startswith('yangshipin'))),'')
        elif self.mode=='web' and action.startswith('cctv:') and official_page(action[5:]):
            url=action[5:]
        else: url=''
        return {'web':{'url':url,'mode':'browser'}} if url else {'msg':'未找到官方观看入口'}
    def detailContent(self, ids):
        results = []
        for url in ids:
            if not official_page(url): continue
            item = next((x for x in self.items() if x['url'] == url), None)
            if not item: continue
            result = card(item,self.spoiler)
            try:
                data = info(url)
                duration = metadata_duration(data)
                if duration:
                    item['duration'] = duration; item['kind'] = category(item['title'], duration)
                    result = card(item,self.spoiler)
                if data.get('image') and not self.spoiler: result['vod_pic'] = data['image']
                groups=native_groups(data)
                if not groups: raise ValueError('没有公开直连媒体')
                result.update(native_playlist(url,groups))
                result['vod_content']='央视公开媒体原始地址；HLS为整条播放清单，MP4分段按官方顺序排列。能否播放以实际网络和平台授权为准。'
            except Exception as exc:
                print('NBA detail:', failure_code(exc))
                result.update({'vod_content':'没有取得可用的官方直连媒体（'+failure_code(exc)+'），不跳转网页。','vod_play_from':'','vod_play_url':''})
            results.append(result)
        return {'list': results}
    def playerContent(self, flag, id, vipFlags):
        try:
            page,key,index=native_play_id(id)
            return select_native(info(page),key,index)
        except Exception as exc:
            print('NBA play:', failure_code(exc)); return {'parse':0, 'jx':0, 'url':'', 'msg':'央视官方视频接口不可用：'+failure_code(exc)}
    def isVideoFormat(self, url): return valid_mp4(url) or bool(re.search(r'\.m3u8(?:$|\?)', url or '', re.I))
    def manualVideoCheck(self): return False
    def localProxy(self, param): return [404, 'text/plain', 'Not supported']
    def destroy(self): pass
+page)
        else:
            count=len(group['urls'])
            sequences.append('#'.join(('播放' if count==1 else '第%02d/%02d段'%(i+1,count))+'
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


def card(item, spoiler=True):
    kind = dict(CLASSES).get(item.get('kind'), 'NBA视频')
    remarks = (item.get('date', '') + ' ' + kind).strip()
    if item.get('duration', 0): remarks += '｜%d分钟' % (item['duration']//60)
    if item.get('probe_status') == 'manifest_ok': remarks += '｜云端清单可达'
    elif item.get('last_error') == 'http_403': remarks += '｜云端403'
    return {'vod_id': item['url'], 'vod_name': safe_title(item,spoiler), 'vod_pic': '' if spoiler else item.get('image', ''), 'vod_remarks': remarks}


def page_cards(cards, pg):
    try: p = max(1, int(pg or 1))
    except (TypeError,ValueError): p = 1
    count = len(cards)
    return {'list': cards[(p-1)*PAGE:p*PAGE], 'page': p, 'pagecount': max(1, (count+PAGE-1)//PAGE), 'limit': PAGE, 'total': count}


def paged(items, pg):
    return page_cards([card(i) for i in items],pg)


def web_card(item, spoiler=True):
    result=card(item,spoiler)
    result['action']='cctv:'+item['url']
    result['vod_remarks']+='｜官方网页'
    return result


def youtube_card(item, spoiler=True):
    result=card(item,spoiler)
    result.update({'vod_id':'yt:'+item['id'],'action':'yt:'+item['id'],'vod_remarks':item['date']+'｜NBA官方YouTube网页'})
    return result


def portal_cards(yangshipin=False):
    return [{'vod_id':'portal:'+ident,'vod_name':name,'vod_remarks':remark,'action':'portal:'+ident,'style':{'type':'list'}} for ident,name,url,remark in OFFICIAL_LINKS if not yangshipin or ident.startswith('yangshipin')]


class Spider(BaseSpider):
    def __init__(self):
        super().__init__(); self._items = []; self._ts = 0; self.index_url = DEFAULT_INDEX; self.offline_only = False
        self.mode='direct'; self.spoiler=True; self.youtube_index=DEFAULT_YOUTUBE_INDEX; self._youtube=[]; self._youtube_ts=0
    def getName(self): return '央视频官方回看' if self.mode=='yangshipin' else ('NBA官方网页' if self.mode=='web' else 'NBA央视体育')
    def init(self, extend=''):
        try:
            cfg = json.loads(extend) if isinstance(extend, str) else (extend or {})
            self.index_url = str(cfg.get('index_url') or DEFAULT_INDEX)
            self.offline_only = bool(cfg.get('offline_only', False))
            self.mode = cfg.get('mode') if cfg.get('mode') in ('web','yangshipin') else 'direct'
            self.spoiler = cfg.get('spoiler',True) is not False
            self.youtube_index = str(cfg.get('youtube_index') or DEFAULT_YOUTUBE_INDEX)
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
            # Avoid blocking the TV on two requests when the periodically refreshed index is already present.
            if not self.offline_only and not saved:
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
    def youtube(self):
        if self._youtube_ts and time.monotonic()-self._youtube_ts<300: return self._youtube
        try:
            data=json.loads(fetch(self.youtube_index))
            self._youtube=[x for x in data.get('items',[]) if isinstance(x,dict) and re.fullmatch(r'[A-Za-z0-9_-]{11}',str(x.get('id',''))) and x.get('url')=='https://www.youtube.com/watch?v='+x['id'] and isinstance(x.get('title'),str) and isinstance(x.get('date'),str)]
        except Exception:
            pass
        self._youtube_ts=time.monotonic()
        return self._youtube
    def homeContent(self, filter):
        if self.mode=='yangshipin': return {'class':[{'type_id':'portals','type_name':'央视频官方回看入口','type_flag':'1'}]}
        classes=[{'type_id':k,'type_name':n} for k,n in CLASSES]
        if self.mode=='web':
            for c in classes: c['type_flag']='1'
            classes=[{'type_id':'portals','type_name':'官方观看入口','type_flag':'1'},*classes]
        if filter:
            return {'class':classes,'filters':{c['type_id']:filter_rows() for c in classes if c['type_id']!='portals'}}
        return {'class':classes}
    def homeVideoContent(self):
        if self.mode in ('web','yangshipin'): return {'list':portal_cards(self.mode=='yangshipin')}
        return page_cards([card(x,self.spoiler) for x in self.items()],1)
    def categoryContent(self, tid, pg, filter, extend):
        extend=extend if isinstance(extend,dict) else {}
        team,days=extend.get('team',''),extend.get('days','')
        if self.mode=='yangshipin': return page_cards(portal_cards(True),pg)
        if self.mode=='web' and tid=='portals': return page_cards(portal_cards(),pg)
        selected=[x for x in self.items() if (tid=='all' or x.get('kind')==tid) and matches(x,team,days)]
        return page_cards([(web_card if self.mode=='web' else card)(x,self.spoiler) for x in selected],pg)
    def searchContent(self, key, quick, pg='1'):
        if self.mode=='yangshipin': return page_cards([x for x in portal_cards(True) if str(key).lower() in (x['vod_name']+' '+x['vod_remarks']).lower()],pg)
        cards=[(web_card if self.mode=='web' else card)(x,self.spoiler) for x in self.items() if matches(x,query=key)]
        return page_cards(cards,pg)
    def action(self, action):
        if self.mode not in ('web','yangshipin') or not isinstance(action,str): return {'msg':'当前站源不支持网页操作'}
        if action.startswith('portal:'):
            url=next((url for ident,name,url,remark in OFFICIAL_LINKS if ident==action[7:] and (self.mode!='yangshipin' or ident.startswith('yangshipin'))),'')
        elif self.mode=='web' and action.startswith('cctv:') and official_page(action[5:]):
            url=action[5:]
        else: url=''
        return {'web':{'url':url,'mode':'browser'}} if url else {'msg':'未找到官方观看入口'}
    def detailContent(self, ids):
        results = []
        for url in ids:
            if not official_page(url): continue
            item = next((x for x in self.items() if x['url'] == url), None)
            if not item: continue
            result = card(item,self.spoiler)
            try:
                data = info(url)
                duration = metadata_duration(data)
                if duration:
                    item['duration'] = duration; item['kind'] = category(item['title'], duration)
                    result = card(item,self.spoiler)
                if data.get('image') and not self.spoiler: result['vod_pic'] = data['image']
                hls(data)
                result.update({'vod_play_from':'央视官方HLS', 'vod_play_url':'播放$'+url, 'vod_content':'央视网公开节目；云端清单检测不代表家庭网络可播。如直连失败，请在“NBA官方网页”源打开同一比赛。'})
            except Exception as exc:
                print('NBA detail:', str(exc))
                result.update({'vod_content':'暂未取得官方播放地址；请在NBA官方网页源打开相应比赛。','vod_play_from':'','vod_play_url':''})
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
+page+'|mp4|'+group['key']+'|'+str(i) for i in range(count)))
    return {'vod_play_from':'$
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


def card(item, spoiler=True):
    kind = dict(CLASSES).get(item.get('kind'), 'NBA视频')
    remarks = (item.get('date', '') + ' ' + kind).strip()
    if item.get('duration', 0): remarks += '｜%d分钟' % (item['duration']//60)
    if item.get('probe_status') == 'manifest_ok': remarks += '｜云端清单可达'
    elif item.get('last_error') == 'http_403': remarks += '｜云端403'
    return {'vod_id': item['url'], 'vod_name': safe_title(item,spoiler), 'vod_pic': '' if spoiler else item.get('image', ''), 'vod_remarks': remarks}


def page_cards(cards, pg):
    try: p = max(1, int(pg or 1))
    except (TypeError,ValueError): p = 1
    count = len(cards)
    return {'list': cards[(p-1)*PAGE:p*PAGE], 'page': p, 'pagecount': max(1, (count+PAGE-1)//PAGE), 'limit': PAGE, 'total': count}


def paged(items, pg):
    return page_cards([card(i) for i in items],pg)


def web_card(item, spoiler=True):
    result=card(item,spoiler)
    result['action']='cctv:'+item['url']
    result['vod_remarks']+='｜官方网页'
    return result


def youtube_card(item, spoiler=True):
    result=card(item,spoiler)
    result.update({'vod_id':'yt:'+item['id'],'action':'yt:'+item['id'],'vod_remarks':item['date']+'｜NBA官方YouTube网页'})
    return result


def portal_cards(yangshipin=False):
    return [{'vod_id':'portal:'+ident,'vod_name':name,'vod_remarks':remark,'action':'portal:'+ident,'style':{'type':'list'}} for ident,name,url,remark in OFFICIAL_LINKS if not yangshipin or ident.startswith('yangshipin')]


class Spider(BaseSpider):
    def __init__(self):
        super().__init__(); self._items = []; self._ts = 0; self.index_url = DEFAULT_INDEX; self.offline_only = False
        self.mode='direct'; self.spoiler=True; self.youtube_index=DEFAULT_YOUTUBE_INDEX; self._youtube=[]; self._youtube_ts=0
    def getName(self): return '央视频官方回看' if self.mode=='yangshipin' else ('NBA官方网页' if self.mode=='web' else 'NBA央视体育')
    def init(self, extend=''):
        try:
            cfg = json.loads(extend) if isinstance(extend, str) else (extend or {})
            self.index_url = str(cfg.get('index_url') or DEFAULT_INDEX)
            self.offline_only = bool(cfg.get('offline_only', False))
            self.mode = cfg.get('mode') if cfg.get('mode') in ('web','yangshipin') else 'direct'
            self.spoiler = cfg.get('spoiler',True) is not False
            self.youtube_index = str(cfg.get('youtube_index') or DEFAULT_YOUTUBE_INDEX)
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
            # Avoid blocking the TV on two requests when the periodically refreshed index is already present.
            if not self.offline_only and not saved:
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
    def youtube(self):
        if self._youtube_ts and time.monotonic()-self._youtube_ts<300: return self._youtube
        try:
            data=json.loads(fetch(self.youtube_index))
            self._youtube=[x for x in data.get('items',[]) if isinstance(x,dict) and re.fullmatch(r'[A-Za-z0-9_-]{11}',str(x.get('id',''))) and x.get('url')=='https://www.youtube.com/watch?v='+x['id'] and isinstance(x.get('title'),str) and isinstance(x.get('date'),str)]
        except Exception:
            pass
        self._youtube_ts=time.monotonic()
        return self._youtube
    def homeContent(self, filter):
        if self.mode=='yangshipin': return {'class':[{'type_id':'portals','type_name':'央视频官方回看入口','type_flag':'1'}]}
        classes=[{'type_id':k,'type_name':n} for k,n in CLASSES]
        if self.mode=='web':
            for c in classes: c['type_flag']='1'
            classes=[{'type_id':'portals','type_name':'官方观看入口','type_flag':'1'},*classes]
        if filter:
            return {'class':classes,'filters':{c['type_id']:filter_rows() for c in classes if c['type_id']!='portals'}}
        return {'class':classes}
    def homeVideoContent(self):
        if self.mode in ('web','yangshipin'): return {'list':portal_cards(self.mode=='yangshipin')}
        return page_cards([card(x,self.spoiler) for x in self.items()],1)
    def categoryContent(self, tid, pg, filter, extend):
        extend=extend if isinstance(extend,dict) else {}
        team,days=extend.get('team',''),extend.get('days','')
        if self.mode=='yangshipin': return page_cards(portal_cards(True),pg)
        if self.mode=='web' and tid=='portals': return page_cards(portal_cards(),pg)
        selected=[x for x in self.items() if (tid=='all' or x.get('kind')==tid) and matches(x,team,days)]
        return page_cards([(web_card if self.mode=='web' else card)(x,self.spoiler) for x in selected],pg)
    def searchContent(self, key, quick, pg='1'):
        if self.mode=='yangshipin': return page_cards([x for x in portal_cards(True) if str(key).lower() in (x['vod_name']+' '+x['vod_remarks']).lower()],pg)
        cards=[(web_card if self.mode=='web' else card)(x,self.spoiler) for x in self.items() if matches(x,query=key)]
        return page_cards(cards,pg)
    def action(self, action):
        if self.mode not in ('web','yangshipin') or not isinstance(action,str): return {'msg':'当前站源不支持网页操作'}
        if action.startswith('portal:'):
            url=next((url for ident,name,url,remark in OFFICIAL_LINKS if ident==action[7:] and (self.mode!='yangshipin' or ident.startswith('yangshipin'))),'')
        elif self.mode=='web' and action.startswith('cctv:') and official_page(action[5:]):
            url=action[5:]
        else: url=''
        return {'web':{'url':url,'mode':'browser'}} if url else {'msg':'未找到官方观看入口'}
    def detailContent(self, ids):
        results = []
        for url in ids:
            if not official_page(url): continue
            item = next((x for x in self.items() if x['url'] == url), None)
            if not item: continue
            result = card(item,self.spoiler)
            try:
                data = info(url)
                duration = metadata_duration(data)
                if duration:
                    item['duration'] = duration; item['kind'] = category(item['title'], duration)
                    result = card(item,self.spoiler)
                if data.get('image') and not self.spoiler: result['vod_pic'] = data['image']
                hls(data)
                result.update({'vod_play_from':'央视官方HLS', 'vod_play_url':'播放$'+url, 'vod_content':'央视网公开节目；云端清单检测不代表家庭网络可播。如直连失败，请在“NBA官方网页”源打开同一比赛。'})
            except Exception as exc:
                print('NBA detail:', str(exc))
                result.update({'vod_content':'暂未取得官方播放地址；请在NBA官方网页源打开相应比赛。','vod_play_from':'','vod_play_url':''})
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
.join(names),'vod_play_url':'$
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


def card(item, spoiler=True):
    kind = dict(CLASSES).get(item.get('kind'), 'NBA视频')
    remarks = (item.get('date', '') + ' ' + kind).strip()
    if item.get('duration', 0): remarks += '｜%d分钟' % (item['duration']//60)
    if item.get('probe_status') == 'manifest_ok': remarks += '｜云端清单可达'
    elif item.get('last_error') == 'http_403': remarks += '｜云端403'
    return {'vod_id': item['url'], 'vod_name': safe_title(item,spoiler), 'vod_pic': '' if spoiler else item.get('image', ''), 'vod_remarks': remarks}


def page_cards(cards, pg):
    try: p = max(1, int(pg or 1))
    except (TypeError,ValueError): p = 1
    count = len(cards)
    return {'list': cards[(p-1)*PAGE:p*PAGE], 'page': p, 'pagecount': max(1, (count+PAGE-1)//PAGE), 'limit': PAGE, 'total': count}


def paged(items, pg):
    return page_cards([card(i) for i in items],pg)


def web_card(item, spoiler=True):
    result=card(item,spoiler)
    result['action']='cctv:'+item['url']
    result['vod_remarks']+='｜官方网页'
    return result


def youtube_card(item, spoiler=True):
    result=card(item,spoiler)
    result.update({'vod_id':'yt:'+item['id'],'action':'yt:'+item['id'],'vod_remarks':item['date']+'｜NBA官方YouTube网页'})
    return result


def portal_cards(yangshipin=False):
    return [{'vod_id':'portal:'+ident,'vod_name':name,'vod_remarks':remark,'action':'portal:'+ident,'style':{'type':'list'}} for ident,name,url,remark in OFFICIAL_LINKS if not yangshipin or ident.startswith('yangshipin')]


class Spider(BaseSpider):
    def __init__(self):
        super().__init__(); self._items = []; self._ts = 0; self.index_url = DEFAULT_INDEX; self.offline_only = False
        self.mode='direct'; self.spoiler=True; self.youtube_index=DEFAULT_YOUTUBE_INDEX; self._youtube=[]; self._youtube_ts=0
    def getName(self): return '央视频官方回看' if self.mode=='yangshipin' else ('NBA官方网页' if self.mode=='web' else 'NBA央视体育')
    def init(self, extend=''):
        try:
            cfg = json.loads(extend) if isinstance(extend, str) else (extend or {})
            self.index_url = str(cfg.get('index_url') or DEFAULT_INDEX)
            self.offline_only = bool(cfg.get('offline_only', False))
            self.mode = cfg.get('mode') if cfg.get('mode') in ('web','yangshipin') else 'direct'
            self.spoiler = cfg.get('spoiler',True) is not False
            self.youtube_index = str(cfg.get('youtube_index') or DEFAULT_YOUTUBE_INDEX)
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
            # Avoid blocking the TV on two requests when the periodically refreshed index is already present.
            if not self.offline_only and not saved:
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
    def youtube(self):
        if self._youtube_ts and time.monotonic()-self._youtube_ts<300: return self._youtube
        try:
            data=json.loads(fetch(self.youtube_index))
            self._youtube=[x for x in data.get('items',[]) if isinstance(x,dict) and re.fullmatch(r'[A-Za-z0-9_-]{11}',str(x.get('id',''))) and x.get('url')=='https://www.youtube.com/watch?v='+x['id'] and isinstance(x.get('title'),str) and isinstance(x.get('date'),str)]
        except Exception:
            pass
        self._youtube_ts=time.monotonic()
        return self._youtube
    def homeContent(self, filter):
        if self.mode=='yangshipin': return {'class':[{'type_id':'portals','type_name':'央视频官方回看入口','type_flag':'1'}]}
        classes=[{'type_id':k,'type_name':n} for k,n in CLASSES]
        if self.mode=='web':
            for c in classes: c['type_flag']='1'
            classes=[{'type_id':'portals','type_name':'官方观看入口','type_flag':'1'},*classes]
        if filter:
            return {'class':classes,'filters':{c['type_id']:filter_rows() for c in classes if c['type_id']!='portals'}}
        return {'class':classes}
    def homeVideoContent(self):
        if self.mode in ('web','yangshipin'): return {'list':portal_cards(self.mode=='yangshipin')}
        return page_cards([card(x,self.spoiler) for x in self.items()],1)
    def categoryContent(self, tid, pg, filter, extend):
        extend=extend if isinstance(extend,dict) else {}
        team,days=extend.get('team',''),extend.get('days','')
        if self.mode=='yangshipin': return page_cards(portal_cards(True),pg)
        if self.mode=='web' and tid=='portals': return page_cards(portal_cards(),pg)
        selected=[x for x in self.items() if (tid=='all' or x.get('kind')==tid) and matches(x,team,days)]
        return page_cards([(web_card if self.mode=='web' else card)(x,self.spoiler) for x in selected],pg)
    def searchContent(self, key, quick, pg='1'):
        if self.mode=='yangshipin': return page_cards([x for x in portal_cards(True) if str(key).lower() in (x['vod_name']+' '+x['vod_remarks']).lower()],pg)
        cards=[(web_card if self.mode=='web' else card)(x,self.spoiler) for x in self.items() if matches(x,query=key)]
        return page_cards(cards,pg)
    def action(self, action):
        if self.mode not in ('web','yangshipin') or not isinstance(action,str): return {'msg':'当前站源不支持网页操作'}
        if action.startswith('portal:'):
            url=next((url for ident,name,url,remark in OFFICIAL_LINKS if ident==action[7:] and (self.mode!='yangshipin' or ident.startswith('yangshipin'))),'')
        elif self.mode=='web' and action.startswith('cctv:') and official_page(action[5:]):
            url=action[5:]
        else: url=''
        return {'web':{'url':url,'mode':'browser'}} if url else {'msg':'未找到官方观看入口'}
    def detailContent(self, ids):
        results = []
        for url in ids:
            if not official_page(url): continue
            item = next((x for x in self.items() if x['url'] == url), None)
            if not item: continue
            result = card(item,self.spoiler)
            try:
                data = info(url)
                duration = metadata_duration(data)
                if duration:
                    item['duration'] = duration; item['kind'] = category(item['title'], duration)
                    result = card(item,self.spoiler)
                if data.get('image') and not self.spoiler: result['vod_pic'] = data['image']
                hls(data)
                result.update({'vod_play_from':'央视官方HLS', 'vod_play_url':'播放$'+url, 'vod_content':'央视网公开节目；云端清单检测不代表家庭网络可播。如直连失败，请在“NBA官方网页”源打开同一比赛。'})
            except Exception as exc:
                print('NBA detail:', str(exc))
                result.update({'vod_content':'暂未取得官方播放地址；请在NBA官方网页源打开相应比赛。','vod_play_from':'','vod_play_url':''})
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
.join(sequences)}


def native_play_id(value):
    if official_page(value): return value,'hls',0
    if not isinstance(value,str): raise ValueError('Invalid playback ID')
    parts=value.split('|')
    if len(parts)!=4 or not official_page(parts[0]) or parts[1]!='mp4' or parts[2] not in MP4_KEYS or not re.fullmatch(r'\d{1,3}',parts[3]):
        raise ValueError('Invalid playback ID')
    return parts[0],parts[2],int(parts[3])


def select_native(data,key,index):
    for group in native_groups(data):
        if group['key']==key and 0<=index<len(group['urls']):
            return {'parse':0,'jx':0,'url':group['urls'][index],'format':group['format'],'header':dict(HEADERS)}
    raise ValueError('No official media for selected format')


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


def card(item, spoiler=True):
    kind = dict(CLASSES).get(item.get('kind'), 'NBA视频')
    remarks = (item.get('date', '') + ' ' + kind).strip()
    if item.get('duration', 0): remarks += '｜%d分钟' % (item['duration']//60)
    if item.get('probe_status') == 'manifest_ok': remarks += '｜云端清单可达'
    elif item.get('last_error') == 'http_403': remarks += '｜云端403'
    return {'vod_id': item['url'], 'vod_name': safe_title(item,spoiler), 'vod_pic': '' if spoiler else item.get('image', ''), 'vod_remarks': remarks}


def page_cards(cards, pg):
    try: p = max(1, int(pg or 1))
    except (TypeError,ValueError): p = 1
    count = len(cards)
    return {'list': cards[(p-1)*PAGE:p*PAGE], 'page': p, 'pagecount': max(1, (count+PAGE-1)//PAGE), 'limit': PAGE, 'total': count}


def paged(items, pg):
    return page_cards([card(i) for i in items],pg)


def web_card(item, spoiler=True):
    result=card(item,spoiler)
    result['action']='cctv:'+item['url']
    result['vod_remarks']+='｜官方网页'
    return result


def youtube_card(item, spoiler=True):
    result=card(item,spoiler)
    result.update({'vod_id':'yt:'+item['id'],'action':'yt:'+item['id'],'vod_remarks':item['date']+'｜NBA官方YouTube网页'})
    return result


def portal_cards(yangshipin=False):
    return [{'vod_id':'portal:'+ident,'vod_name':name,'vod_remarks':remark,'action':'portal:'+ident,'style':{'type':'list'}} for ident,name,url,remark in OFFICIAL_LINKS if not yangshipin or ident.startswith('yangshipin')]


class Spider(BaseSpider):
    def __init__(self):
        super().__init__(); self._items = []; self._ts = 0; self.index_url = DEFAULT_INDEX; self.offline_only = False
        self.mode='direct'; self.spoiler=True; self.youtube_index=DEFAULT_YOUTUBE_INDEX; self._youtube=[]; self._youtube_ts=0
    def getName(self): return '央视频官方回看' if self.mode=='yangshipin' else ('NBA官方网页' if self.mode=='web' else 'NBA央视体育')
    def init(self, extend=''):
        try:
            cfg = json.loads(extend) if isinstance(extend, str) else (extend or {})
            self.index_url = str(cfg.get('index_url') or DEFAULT_INDEX)
            self.offline_only = bool(cfg.get('offline_only', False))
            self.mode = cfg.get('mode') if cfg.get('mode') in ('web','yangshipin') else 'direct'
            self.spoiler = cfg.get('spoiler',True) is not False
            self.youtube_index = str(cfg.get('youtube_index') or DEFAULT_YOUTUBE_INDEX)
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
            # Avoid blocking the TV on two requests when the periodically refreshed index is already present.
            if not self.offline_only and not saved:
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
    def youtube(self):
        if self._youtube_ts and time.monotonic()-self._youtube_ts<300: return self._youtube
        try:
            data=json.loads(fetch(self.youtube_index))
            self._youtube=[x for x in data.get('items',[]) if isinstance(x,dict) and re.fullmatch(r'[A-Za-z0-9_-]{11}',str(x.get('id',''))) and x.get('url')=='https://www.youtube.com/watch?v='+x['id'] and isinstance(x.get('title'),str) and isinstance(x.get('date'),str)]
        except Exception:
            pass
        self._youtube_ts=time.monotonic()
        return self._youtube
    def homeContent(self, filter):
        if self.mode=='yangshipin': return {'class':[{'type_id':'portals','type_name':'央视频官方回看入口','type_flag':'1'}]}
        classes=[{'type_id':k,'type_name':n} for k,n in CLASSES]
        if self.mode=='web':
            for c in classes: c['type_flag']='1'
            classes=[{'type_id':'portals','type_name':'官方观看入口','type_flag':'1'},*classes]
        if filter:
            return {'class':classes,'filters':{c['type_id']:filter_rows() for c in classes if c['type_id']!='portals'}}
        return {'class':classes}
    def homeVideoContent(self):
        if self.mode in ('web','yangshipin'): return {'list':portal_cards(self.mode=='yangshipin')}
        return page_cards([card(x,self.spoiler) for x in self.items()],1)
    def categoryContent(self, tid, pg, filter, extend):
        extend=extend if isinstance(extend,dict) else {}
        team,days=extend.get('team',''),extend.get('days','')
        if self.mode=='yangshipin': return page_cards(portal_cards(True),pg)
        if self.mode=='web' and tid=='portals': return page_cards(portal_cards(),pg)
        selected=[x for x in self.items() if (tid=='all' or x.get('kind')==tid) and matches(x,team,days)]
        return page_cards([(web_card if self.mode=='web' else card)(x,self.spoiler) for x in selected],pg)
    def searchContent(self, key, quick, pg='1'):
        if self.mode=='yangshipin': return page_cards([x for x in portal_cards(True) if str(key).lower() in (x['vod_name']+' '+x['vod_remarks']).lower()],pg)
        cards=[(web_card if self.mode=='web' else card)(x,self.spoiler) for x in self.items() if matches(x,query=key)]
        return page_cards(cards,pg)
    def action(self, action):
        if self.mode not in ('web','yangshipin') or not isinstance(action,str): return {'msg':'当前站源不支持网页操作'}
        if action.startswith('portal:'):
            url=next((url for ident,name,url,remark in OFFICIAL_LINKS if ident==action[7:] and (self.mode!='yangshipin' or ident.startswith('yangshipin'))),'')
        elif self.mode=='web' and action.startswith('cctv:') and official_page(action[5:]):
            url=action[5:]
        else: url=''
        return {'web':{'url':url,'mode':'browser'}} if url else {'msg':'未找到官方观看入口'}
    def detailContent(self, ids):
        results = []
        for url in ids:
            if not official_page(url): continue
            item = next((x for x in self.items() if x['url'] == url), None)
            if not item: continue
            result = card(item,self.spoiler)
            try:
                data = info(url)
                duration = metadata_duration(data)
                if duration:
                    item['duration'] = duration; item['kind'] = category(item['title'], duration)
                    result = card(item,self.spoiler)
                if data.get('image') and not self.spoiler: result['vod_pic'] = data['image']
                hls(data)
                result.update({'vod_play_from':'央视官方HLS', 'vod_play_url':'播放$'+url, 'vod_content':'央视网公开节目；云端清单检测不代表家庭网络可播。如直连失败，请在“NBA官方网页”源打开同一比赛。'})
            except Exception as exc:
                print('NBA detail:', str(exc))
                result.update({'vod_content':'暂未取得官方播放地址；请在NBA官方网页源打开相应比赛。','vod_play_from':'','vod_play_url':''})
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
