"""Offline regression of stable configuration and real catalogue snapshots."""
import json,unittest
from datetime import datetime,timedelta
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from bili import official as o
from spider import official_clips
from scripts.release_configs import make_configs
ROOT=Path(__file__).resolve().parents[1]
def read(name):return json.loads((ROOT/name).read_text(encoding='utf-8'))

class TestStableRelease(unittest.TestCase):
    def test_published_configs_match_generator(self):
        for name,expected in make_configs('dustweb/nba-tvbox','main','1.0.0').items():
            self.assertEqual(read(name),expected)
            for site in expected['sites']:
                self.assertEqual(site['type'],3)
                self.assertIn('/v1.0.0/',site['api'])
                self.assertIn('/main/data/',json.loads(site['ext'])['index_url'])
                self.assertIn(site['key'],('nba_bili_official','nba_official_clips'))
    def test_live_metadata_snapshot_is_compatible(self):
        data=read('data/bili-nba.json')
        if not data.get('items'):self.skipTest('No verified Bilibili snapshot')
        stamp=max(datetime.fromisoformat(x['checked_at']) for x in data['items'])
        items=o.public_index(data,stamp)
        self.assertTrue(items)
        for x in items:
            self.assertTrue(o.parts_for(x))
            c=o.card(x)
            self.assertEqual(c['vod_id'],x['bvid'])
            self.assertNotIn('action',c)
            self.assertTrue(o.episode_playlist(x))
        self.assertEqual(len({x['bvid'] for x in items}),len(items))
        self.assertEqual(o.public_index(data,stamp+timedelta(days=15)),[])
    def test_bad_index_rows_are_isolated(self):
        data=read('data/bili-nba.json')
        if not data.get('items'):self.skipTest('No verified Bilibili snapshot')
        x=data['items'][0];stamp=datetime.fromisoformat(x['checked_at'])
        rows=[None,{**x,'parts':None},{**x,'parts':[None]},{**x,'owner_mid':0},x,x]
        self.assertEqual(o.public_index({'owner_mid':o.OFFICIAL_MID,'items':rows},stamp),[x])
        self.assertEqual(o.public_index({'owner_mid':123,'items':[x]},stamp),[])
        self.assertEqual(o.public_index({'owner_mid':o.OFFICIAL_MID,'items':None},stamp),[])
    def test_native_error_never_returns_web_or_token(self):
        data=read('data/bili-nba.json')
        if not data.get('items'):self.skipTest('No verified Bilibili snapshot')
        x=data['items'][0];s=o.Spider()
        with patch.object(s,'items',return_value=[x]),patch.object(o,'view',side_effect=HTTPError('https://example.test/?token=secret',403,'denied',None,None)):
            play=s.playerContent('',x['bvid'],[])
            self.assertEqual(play['url'],'')
            self.assertIn('403',play['msg'])
            self.assertNotIn('secret',str(play))
            self.assertNotIn('web',play)
    def test_independent_source_snapshot(self):
        for x in read('data/newsroom.json').get('items',[]):
            self.assertTrue(official_clips.valid_media(x['url']))
            self.assertEqual(x['status'],'decode_ok')
            self.assertGreater(x['frames'],0)
if __name__=='__main__':unittest.main()
