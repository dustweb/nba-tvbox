import unittest
from datetime import datetime,timezone
from unittest.mock import patch
from bili import official as o
BV=o.SAMPLE
MEDIA='https://upos-hz-mirrorakam.akamaized.net/example.mp4?token=fixture'
V={'bvid':BV,'owner':{'name':'NBA','mid':123},'rights':{},'cid':456,'duration':600,'title':'NBA官方集锦','pubdate':int(datetime.now(timezone.utc).timestamp()),'pages':[{'cid':456}]}
class Tests(unittest.TestCase):
    def test_record_eligibility(self):
        self.assertEqual(o.record(BV,V,123)['owner_mid'],123)
        self.assertIsNone(o.record(BV,V,987))
        self.assertIsNone(o.record(BV,{**V,'rights':{'pay':1}},123))
        self.assertIsNone(o.record(BV,{**V,'rights':{'no_reprint':1}},123))
        self.assertIsNone(o.record(BV,{**V,'pages':[{'cid':456},{'cid':457}]},123))
    def test_combined_original_only(self):
        x=o.record(BV,V)
        data={'format':'mp4','durl':[{'url':MEDIA,'length':600000}]}
        with patch.object(o,'request',return_value=data) as q:
            self.assertEqual(o.original_media(BV,x),MEDIA)
            self.assertEqual(q.call_args.args[1]['qn'],16)
        with patch.object(o,'request',return_value={**data,'is_preview':1}):
            with self.assertRaises(ValueError):o.original_media(BV,x)
        with patch.object(o,'request',return_value={'format':'mp4','durl':[{'url':MEDIA,'length':120000}]}):
            with self.assertRaises(ValueError):o.original_media(BV,x)
    def test_native(self):
        x=o.record(BV,V);x.update(status='decode_ok',frames=12,checked_at=datetime.now(timezone.utc).isoformat())
        self.assertTrue(o.verified(x))
        s=o.Spider()
        with patch.object(s,'items',return_value=[x]),patch.object(o,'view',return_value=V),patch.object(o,'original_media',return_value=MEDIA):
            self.assertEqual(s.playerContent('',BV,[])['url'],MEDIA)
            self.assertEqual(s.playerContent('',BV,[])['parse'],0)
            self.assertNotIn('action',s.detailContent([BV])['list'][0])
            self.assertEqual(s.playerContent('','unlisted',[])['url'],'')
    def test_collect_allowlist(self):
        data={'items_lists':{'series_list':[{'meta':{'mid':123},'archives':[{'bvid':BV,'pubdate':100},{'bvid':BV,'pubdate':101,'pay':1}]},{'meta':{'mid':456},'archives':[{'bvid':BV,'pubdate':102}]}]}}
        self.assertEqual(o.collection_candidates(123,data),[BV])
        self.assertFalse(o.url_ok('https://bilivideo.com.evil.test/x.mp4',True))
        self.assertFalse(o.url_ok('http://upos-hz-mirrorakam.akamaized.net/a.mp4',True))
    def test_categories(self):
        self.assertEqual(o.classify('湖人VS勇士 比赛集锦',180),'game')
        self.assertEqual(o.classify('2016年西决经典回放 勇士VS雷霆',6000),'replay')
        self.assertEqual(o.classify('NBA十佳球',180),'top')
        self.assertNotEqual(o.classify('全场高光集锦',6000),'replay')
    def test_archives_and_pagination(self):
        p={'items_lists':{'seasons_list':[{'meta':{'mid':123,'season_id':77,'name':'经典回放'},'archives':[{'bvid':BV,'pubdate':100,'title':'NBA精彩集锦','duration':200}]}]}}
        self.assertEqual(o.collection_records(123,p)[BV]['kind'],'highlight')
        group=o.collection_groups(123,p)[0]
        with patch.object(o,'request',return_value={}) as r:
            o.collection_archive(123,group,2)
            self.assertEqual(r.call_args.args[1]['page_num'],2)
    def test_plan_rotation(self):
        from bili import update as u
        now=datetime.now(timezone.utc)
        a={'bvid':BV,'pubdate':10,'kind':'highlight'}
        b={'bvid':'BV1joWv6sE5h','pubdate':20,'kind':'game'}
        c={'bvid':'BV1iTHz64ExW','pubdate':30,'kind':'other'}
        old={BV:{'status':'decode_failed','checked_at':now.isoformat()}}
        self.assertEqual(u.plan({x['bvid']:x for x in (a,b,c)},old,{},now,2),[b['bvid'],c['bvid']])
        self.assertNotIn(BV,u.plan({BV:a},old,{},now,2))
if __name__=='__main__':unittest.main()
