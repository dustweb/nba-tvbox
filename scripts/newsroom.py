"""Bounded discovery of openly embedded NBA newsroom video elements.
Only standard visible HTML video/source and direct MP4 anchor links. No player
API, hidden application state, credential, guessed path or access-control bypass.
"""
import hashlib,re,json
from datetime import datetime,timezone,timedelta
from html.parser import HTMLParser
from urllib.parse import urlsplit,urljoin
from urllib.request import Request,build_opener
from urllib.robotparser import RobotFileParser
from urllib.error import HTTPError
from spider import official_clips,espn,nba

AGENT='NBA-TVBox/1.0 public newsroom index'
NEWS='https://www.nba.com/news'
SEEDS=[
    ('https://www.nba.com/jazz/news/utah-jazz-film-study-darryn-peterson-is-finding-his-groove','2026-11-13','爵士官网：彼得森比赛分析'),
    ('https://www.nba.com/news/4-takeaways-warriors-historic-turnaround','','勇士比赛分析'),
    ('https://www.nba.com/news/visualizing-the-game-luka-doncic-first-10-games','','东契奇比赛分析'),
    ('https://www.nba.com/news/inside-the-sixers-surprising-start','2026-11-10','76人赛季分析'),
]

def allow_html(url):
    return url in (NEWS,'https://www.nba.com/robots.txt') or official_clips.valid_source(url)

def fetch_html(url):
    if not allow_html(url):raise ValueError('Unapproved newsroom URL')
    with build_opener(espn.SafeRedirect(allow_html)).open(Request(url,headers={'User-Agent':AGENT,'Accept':'text/html,text/plain'}),timeout=12) as r:
        body=r.read(6*1024*1024+1)
        if len(body)>6*1024*1024:raise ValueError('HTML too large')
        return body.decode('utf-8','replace')

def clean_link(href):
    p=urlsplit(urljoin(NEWS,href))
    return p._replace(query='',fragment='').geturl()

def date_only(value):
    if not isinstance(value,str):return ''
    m=re.match(r'^(\d{4}-\d{2}-\d{2})(?:T|$|\s)',value.strip())
    if not m:return ''
    try:return datetime.fromisoformat(m.group(1)).date().isoformat()
    except ValueError:return ''

class Parser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True);self.media=[];self.links=[];self.dates=[];self.title='';self.video_depth=0;self.ignored=[];self.restricted=False
    def handle_starttag(self,tag,attrs):
        d=dict(attrs)
        if tag in ('script','style','template','noscript'):
            self.ignored.append(tag);return
        if self.ignored:return
        if tag=='meta':
            prop=(d.get('property') or d.get('name') or d.get('itemprop') or '').lower()
            val=d.get('content') or ''
            if prop in ('article:published_time','datepublished','publishdate','pubdate','parsely-pub-date'):
                day=date_only(val)
                if day:self.dates.append(day)
            if prop=='og:title':self.title=' '.join(val.split())[:160]
            if prop in ('isaccessibleforfree','requireslogin','requireauthentication','requiressubscription'):
                if (prop=='isaccessibleforfree' and val.lower()=='false') or (prop!='isaccessibleforfree' and val.lower()=='true'):self.restricted=True
        if tag=='video':
            self.video_depth+=1
            self.add_media(d.get('src',''))
        elif tag=='source' and self.video_depth:
            self.add_media(d.get('src',''))
        elif tag=='a':
            href=d.get('href','')
            if href:
                self.add_media(href)
                url=clean_link(href)
                if official_clips.valid_source(url):self.links.append(url)
    def handle_endtag(self,tag):
        if self.ignored:
            if tag==self.ignored[-1]:self.ignored.pop()
            return
        if tag=='video':self.video_depth=max(0,self.video_depth-1)
    def add_media(self,url):
        if official_clips.valid_media(url) and url not in self.media:self.media.append(url)

def extract(html,source,known_date='',label=''):
    p=Parser();p.feed(html)
    if p.restricted:return []
    day=next(iter(p.dates),'') or date_only(known_date)
    if not day:return []
    today=datetime.now(timezone.utc).date()
    age=today-datetime.fromisoformat(day).date()
    if not timedelta(0)<=age<=timedelta(days=30):return []
    # Use generic Chinese labels: article publication date need not equal match date.
    label=label or 'NBA官网文章公开片段'
    return [{'id':'news_'+hashlib.sha256(url.encode()).hexdigest()[:24],
             'title':label+'（%d）'%(i+1),'date':day,'kind':'newsroom',
             'url':url,'source':source}
            for i,url in enumerate(p.media[:12])]

def discover(max_articles=7):
    report={'status':'ok','articles':[],'candidates':0}
    try:
        r=RobotFileParser();r.parse(fetch_html('https://www.nba.com/robots.txt').splitlines())
    except Exception as exc:
        if isinstance(exc,HTTPError) and exc.code==404:
            r=RobotFileParser();r.parse(['User-agent: *','Disallow:'])
        else:
            report['status']='robots_'+nba.failure_code(exc);return [],report
    if not r.can_fetch(AGENT,NEWS):
        report['status']='robots_denied';return [],report
    selected=list(SEEDS)
    try:
        p=Parser();p.feed(fetch_html(NEWS))
        relevant=[u for u in p.links if re.search(r'film-study|takeaways|the-athletic|recap|highlights|visualizing-the-game',u,re.I)]
        seen={u for u,d,t in selected}
        for u in relevant:
            if u not in seen:selected.append((u,'',''));seen.add(u)
    except Exception as exc:
        report['status']='news_'+nba.failure_code(exc)
        if isinstance(exc,HTTPError) and exc.code in (401,403,429):return [],report
    result=[];seen=set()
    for source,day,label in selected[:max_articles]:
        if not r.can_fetch(AGENT,source):
            report['articles'].append({'source':source,'status':'robots_denied'});continue
        try:
            items=extract(fetch_html(source),source,day,label)
            report['articles'].append({'source':source,'status':'ok','candidates':len(items)})
            for x in items:
                if x['url'] not in seen:result.append(x);seen.add(x['url'])
        except Exception as exc:
            report['articles'].append({'source':source,'status':nba.failure_code(exc)})
            if isinstance(exc,HTTPError) and exc.code in (401,403,429):break
    report['candidates']=len(result)
    return result,report
