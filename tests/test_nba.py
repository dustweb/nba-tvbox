import unittest
from unittest.mock import patch
from spider import nba
URL = 'https://sports.cctv.com/2026/11/25/VIDE9l5hdiKSWxiRBMUgzQsa261125.shtml'
FIXTURE = '<a href="'+URL+'">[NBA]NBA杯11月25日：独行侠VS掘金</a>'
class Tests(unittest.TestCase):
    def test_catalog(self):
        a = nba.parse_catalog(FIXTURE*2+'<a href="https://example.com/2026/11/25/VIDEa.shtml">[NBA]假链接</a>')
        self.assertEqual(len(a),1); self.assertEqual(a[0]['kind'],'candidate'); self.assertEqual(a[0]['date'],'2026-11-25')
    def test_category(self):
        self.assertEqual(nba.category('NBA全场集锦', 9000),'highlight')
        self.assertEqual(nba.category('湖人VS勇士', 9000),'candidate')
        self.assertEqual(nba.category('湖人VS勇士 全场录像', 9000),'replay')
        self.assertEqual(nba.category('NBA五佳球'),'top')
    def test_spoilers(self):
        self.assertNotIn('120-101',nba.display_name('独行侠VS掘金 120-101'))
        self.assertNotIn('战胜',nba.display_name('独行侠战胜掘金'))
    def test_guid(self):
        self.assertEqual(nba.extract_guid('var guid = "'+'a'*32+'";'),'a'*32)
        with self.assertRaises(ValueError): nba.extract_guid('no guid')
    def test_hls(self):
        u='https://example.org/master.m3u8?token=fixture'
        self.assertEqual(nba.hls({'hls_url':u}),u)
        with self.assertRaises(ValueError): nba.hls({'hls_url':'https://example.org/no'})
    def test_info_status(self):
        with patch.object(nba,'fetch',side_effect=['var guid="'+'a'*32+'"','{"status":"403","hls_url":"https://example.org/master.m3u8"}']):
            with self.assertRaises(ValueError): nba.info(URL)
    def test_spider(self):
        s=nba.Spider(); s.init(''); self.assertEqual(len(s.homeContent(False)['class']),7); s.index_url=''
        with patch.object(nba,'fetch',return_value=FIXTURE):
            self.assertEqual(s.searchContent('独行侠',False)['total'],1)
            self.assertEqual(s.categoryContent('candidate','1',False,{})['total'],1)
        with patch.object(nba,'info',return_value={'status':'001','hls_url':'https://example.org/master.m3u8','totalLength':7200}):
            self.assertEqual(s.detailContent([URL])['list'][0]['vod_play_from'],'央视官方HLS')
            self.assertEqual(s.playerContent('央视官方HLS',URL,[])['url'],'https://example.org/master.m3u8')
    def test_failed_play(self):
        s=nba.Spider()
        with patch.object(nba,'info',side_effect=ValueError('offline')):
            self.assertEqual(s.playerContent('',URL,[])['url'],'')
    def test_duration(self):
        self.assertEqual(nba.duration_seconds('01:30:00'),5400)
        self.assertEqual(nba.duration_seconds('bad'),0)
    def test_nested_duration(self):
        self.assertEqual(nba.metadata_duration({'video': {'totalLength': '5420.5'}}),5420)
        self.assertEqual(nba.metadata_duration({'data':{'video':{'duration':'01:10:00'}}}),4200)
        self.assertEqual(nba.metadata_duration({'duration':-2}),0)
    def test_long_candidate(self):
        self.assertEqual(nba.category('NBA杯11月25日：独行侠VS掘金',7200),'long')
        self.assertEqual(nba.category('NBA杯全场集锦：独行侠VS掘金',7200),'highlight')
    def test_hls_manifest(self):
        master='#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=1000\nchild.m3u8\n'
        vod='#EXTM3U\n#EXTINF:10.5,\na.ts\n#EXTINF:5.5,\nb.ts\n#EXT-X-ENDLIST\n'
        with patch.object(nba,'fetch',side_effect=[master,vod]) as mock:
            self.assertEqual(nba.check_manifest('https://example.org/master.m3u8')['duration'],16)
            self.assertEqual(mock.call_args.args[0],'https://example.org/child.m3u8')
        with patch.object(nba,'fetch',return_value=vod.replace('#EXT-X-ENDLIST','')):
            self.assertEqual(nba.check_manifest('https://example.org/live.m3u8')['duration'],0)
        with patch.object(nba,'fetch',return_value='<html>blocked</html>'):
            with self.assertRaises(ValueError): nba.check_manifest('https://example.org/bad.m3u8')
    def test_title_image(self):
        html='<a href="'+URL+'" title="[NBA]常规赛：湖人VS勇士"><img data-original="https://example.org/a.jpg">看视频</a>'
        self.assertEqual(nba.parse_catalog(html)[0]['image'],'https://example.org/a.jpg')
    def test_probe_rotation(self):
        from scripts.update import choose_probes
        items=[{'kind':'candidate','date':'2026-11-28','checked_at':'2026-11-28T12:00:00'},{'kind':'candidate','date':'2026-11-27'},{'kind':'highlight','date':'2026-11-28'}]
        selected=choose_probes(items,2)
        self.assertEqual(selected[0]['date'],'2026-11-27'); self.assertEqual(selected[1]['kind'],'highlight')
if __name__=='__main__': unittest.main()
