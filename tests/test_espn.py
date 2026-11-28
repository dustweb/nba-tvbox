import unittest
from unittest.mock import patch
from datetime import datetime,timezone,timedelta
from spider import espn

URL='https://espnmedia-cdn.akamaized.net/espn/media/16x9/wsc/2026/1117/example.mp4'
EVENT={'event_id':'401909994','date':'2026-11-17','teams':['ORL','BOS']}
def video(**kw):
    x={'id':50507253,'headline':'Orlando Magic vs. Boston Celtics: Game Highlights','duration':74,'originalPublishDate':'2026-11-17T02:45:53Z','links':{'source':{'HD':{'href':URL}}}}
    x.update(kw);return x
def item():
    x=espn.candidates(EVENT,{'videos':[video()]})[0]
    x.update({'probe':'mp4_header_ok','checked_at':datetime.now(timezone.utc).isoformat()})
    return x

class TestESPN(unittest.TestCase):
    def test_original_mp4(self):
        x=item();self.assertEqual(x['url'],URL);self.assertEqual(x['kind'],'recap');self.assertTrue(espn.verified(x))
        self.assertIn('凯尔特人',espn.title(x));self.assertTrue(espn.match(x,'魔术'))
    def test_explicit_restrictions(self):
        for opts in ({'requiresAuth':True},{'premium':True},{'geoRestrictions':{'allowedCountries':['US']}},{'allowedCountries':['US']},{'drm':True}):
            self.assertEqual(espn.candidates(EVENT,{'videos':[video(**opts)]}),[])
    def test_media_allowlist(self):
        for url in ('https://evil.example/a.mp4',URL+'?token=test',URL+'#x',URL.replace('https:','http:'),'https://user@espnmedia-cdn.akamaized.net/a.mp4'):
            self.assertFalse(espn.valid_media(url))
        self.assertTrue(espn.valid_media(URL))
    def test_completed_games(self):
        x={'id':401909994,'date':'2026-11-17T01:00:00Z','status':{'type':{'completed':True}},'competitions':[{'competitors':[{'team':{'abbreviation':'ORL'}},{'team':{'abbreviation':'BOS'}}]}]}
        self.assertEqual(espn.completed_events({'events':[x]})[0]['teams'],['ORL','BOS'])
        x['status']['type']['completed']=False;self.assertEqual(espn.completed_events({'events':[x]}),[])
    def test_native_and_expiry(self):
        x=item();s=espn.Spider()
        with patch.object(s,'items',return_value=[x]):
            detail=s.detailContent([x['id']])['list'][0]
            self.assertNotIn('action',detail)
            play=s.playerContent('',x['id'],[])
            self.assertEqual(play['url'],URL);self.assertEqual(play['parse'],0);self.assertEqual(play['jx'],0)
            self.assertEqual(s.playerContent('','other',[])['url'],'')
        x['checked_at']=(datetime.now(timezone.utc)-timedelta(days=4)).isoformat()
        self.assertFalse(espn.verified(x))
    def test_mp4_header_not_html(self):
        class Response:
            status=206
            class Headers:
                def get_content_type(self):return 'video/mp4'
            headers=Headers()
            def __init__(self,b):self.b=b
            def __enter__(self):return self
            def __exit__(self,*a):pass
            def read(self,n):return self.b[:n]
        for body,expect in [(b'\x00\x00\x00\x18ftypisom0000',True),(b'<html>blocked</html>',False)]:
            with patch.object(espn,'build_opener') as o:
                o.return_value.open.return_value=Response(body)
                self.assertEqual(espn.mp4_header(URL),expect)
    def test_filter_diagnostics(self):
        reasons={}
        self.assertEqual(espn.candidates(EVENT,{},reasons),[])
        self.assertEqual(reasons['videos_missing_or_not_list'],1)
        espn.candidates(EVENT,{'videos':[]},reasons)
        self.assertEqual(reasons['videos_empty'],1)
        x=espn.candidates(EVENT,{'videos':[video(premium=True),video(duration=0),video(links={}),video(links={'source':{'href':'https://example.org/not.mp4'}}),video()]},reasons)
        self.assertEqual(len(x),1)
        self.assertEqual(reasons['videos_seen'],5)
        self.assertEqual(reasons['explicit_access_restriction'],1)
        self.assertEqual(reasons['duration_outside_short_clip_range'],1)
        self.assertEqual(reasons['missing_source'],1)
        self.assertEqual(reasons['no_unrestricted_https_mp4'],1)
        self.assertEqual(reasons['accepted_candidate'],1)
if __name__=='__main__':unittest.main()
