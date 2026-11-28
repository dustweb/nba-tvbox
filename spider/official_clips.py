# -*- coding: utf-8 -*-
"""Small independent library of clips published as direct MP4 on NBA.com news pages.
No guessed URLs, page navigation, or subscription access. Historical clips only.
"""
try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider: pass

CLIPS = [
    {'id':'klay','title':'汤普森比赛三分片段','date':'2026-01','url':'https://cdn.nba.com/manage/2026/01/Klay.mp4','source':'https://www.nba.com/news/the-athletic-klay-thompson-love-for-the-game-keeps-him-going'},
    {'id':'hawks_challenge','title':'湖人对老鹰比赛片段（一）','date':'2026-01','url':'https://cdn.nba.com/manage/2026/01/Hawks-failed-challenge.mp4','source':'https://www.nba.com/news/the-athletic-lakers-reveal-their-blueprint'},
    {'id':'luka','title':'东契奇比赛片段','date':'2026-01','url':'https://cdn.nba.com/manage/2026/01/Luka-7th-turnover.mp4','source':'https://www.nba.com/news/the-athletic-lakers-reveal-their-blueprint'},
    {'id':'stew_queta','title':'斯图尔特对凯尔特人防守片段','date':'2026-01','url':'https://cdn.nba.com/manage/2026/01/Stew-block-on-Queta.mp4','source':'https://www.nba.com/news/the-athletic-secret-to-isaiah-stewarts-shot-blocking-prowess'},
    {'id':'stew_hawks','title':'斯图尔特对老鹰防守片段','date':'2026-01','url':'https://cdn.nba.com/manage/2026/01/Stew-block-on-Hawks.mp4','source':'https://www.nba.com/news/the-athletic-secret-to-isaiah-stewarts-shot-blocking-prowess'},
]
BY_ID={x['id']:x for x in CLIPS}


def card(x):
    return {'vod_id':x['id'],'vod_name':x['title'],'vod_pic':'','vod_remarks':x['date']+'｜历史短片・非全场'}


class Spider(BaseSpider):
    def init(self,extend=''): pass
    def getName(self): return 'NBA官网历史短片'
    def getDependence(self): return []
    def homeContent(self,filter): return {'class':[{'type_id':'clips','type_name':'官方历史短片'}]}
    def homeVideoContent(self): return {'list':[card(x) for x in CLIPS]}
    def categoryContent(self,tid,pg,filter,extend):
        return {'list':[card(x) for x in CLIPS] if str(pg)=='1' else [],'page':1,'pagecount':1,'limit':len(CLIPS),'total':len(CLIPS)}
    def searchContent(self,key,quick,pg='1'):
        return {'list':[card(x) for x in CLIPS if str(key).lower() in ('NBA '+x['title']+' '+x['date']).lower()]}
    def detailContent(self,ids):
        out=[]
        for ident in ids:
            if ident not in BY_ID: continue
            x=BY_ID[ident];c=card(x)
            c.update({'vod_play_from':'NBA官网原始MP4','vod_play_url':'播放$'+ident,'vod_content':'NBA官网公开新闻内嵌历史短片；不是近期比赛集锦或完整录像。来源：'+x['source']})
            out.append(c)
        return {'list':out}
    def playerContent(self,flag,id,vipFlags):
        if id not in BY_ID: return {'parse':0,'jx':0,'url':'','msg':'未知官方短片'}
        return {'parse':0,'jx':0,'url':BY_ID[id]['url'],'format':'video/mp4'}
    def action(self,action): return {'msg':'本源只支持内置播放器'}
    def isVideoFormat(self,url): return any(x['url']==url for x in CLIPS)
    def manualVideoCheck(self): return False
    def localProxy(self,param): return [404,'text/plain','Not supported']
    def destroy(self): pass
