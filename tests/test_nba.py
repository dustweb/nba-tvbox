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
    def test_team_aliases(self):
        self.assertEqual(set(nba.team_ids('LAKERS at WARRIORS')),{'LAL','GSW'})
        self.assertTrue(nba.matches({'title':'[NBA]独行侠VS湖人','date':'2026-11-25'},team='DAL',query='LAL'))
        self.assertFalse(nba.matches({'title':'火箭VS勇士','date':'2026-11-25'},team='LAL'))
        self.assertEqual(len(nba.TEAMS),30)
    def test_strict_spoiler(self):
        c=nba.card({'url':URL,'title':'[NBA]湖人120-101战胜勇士','image':'https://example.org/pic.jpg','date':'2026-11-25','kind':'highlight'})
        self.assertNotIn('120',c['vod_name']); self.assertNotIn('战胜',c['vod_name'])
        self.assertEqual(c['vod_pic'],'')
    def test_web_mode(self):
        s=nba.Spider(); s.init('{"mode":"web"}')
        self.assertEqual(s.homeContent(True)['class'][0]['type_id'],'portals')
        self.assertIn('team',[x['key'] for x in s.homeContent(True)['filters']['all']])
        self.assertEqual(s.action('portal:nba')['web']['url'],'https://www.nba.com/watch/list/collection/classic-games')
        self.assertEqual(s.action('cctv:'+URL)['web']['url'],URL)
        self.assertNotIn('web',s.action('cctv:https://example.org/2026/11/25/VIDEa.shtml'))
        self.assertNotIn('web',s.action('portal:unknown'))
        with patch.object(s,'items',return_value=[{'url':URL,'title':'[NBA]独行侠VS掘金','date':'2026-11-25','kind':'candidate'}]):
            c=s.categoryContent('all','1',True,{'team':'DAL'})['list'][0]
            self.assertEqual(c['action'],'cctv:'+URL)
    def test_youtube_feed(self):
        channel=nba.YOUTUBE_CHANNEL
        xml='<feed xmlns="http://www.w3.org/2005/Atom" xmlns:yt="http://www.youtube.com/xml/schemas/2015"><yt:channelId>'+channel+'</yt:channelId><entry><yt:videoId>abcdefghijk</yt:videoId><yt:channelId>'+channel+'</yt:channelId><title>LAKERS at WARRIORS | FULL GAME HIGHLIGHTS</title><published>2026-11-25T00:00:00Z</published></entry></feed>'
        item=nba.youtube_items(xml)[0]
        self.assertEqual(item['kind'],'highlight')
        self.assertEqual(item['url'],'https://www.youtube.com/watch?v=abcdefghijk')
        with self.assertRaises(ValueError): nba.youtube_items(xml.replace(channel,'not-nba'))
        s=nba.Spider(); s.init('{"mode":"web"}')
        with patch.object(s,'youtube',return_value=[item]):
            self.assertNotIn('web',s.action('yt:abcdefghijk'))
            self.assertNotIn('web',s.action('yt:zzzzzzzzzzz'))
    def test_official_url_restrictions(self):
        self.assertTrue(nba.official_page(URL))
        self.assertFalse(nba.official_page(URL+'?other=1'))
        self.assertFalse(nba.official_page(URL.replace('sports.cctv.com','a@sports.cctv.com')))
        self.assertFalse(nba.official_page(None))
    def test_paging_invalid(self):
        self.assertEqual(nba.page_cards([], 'invalid')['page'],1)
    def test_yangshipin_portals(self):
        s=nba.Spider(); s.init('{"mode":"yangshipin"}')
        self.assertEqual(s.homeContent(False)['class'][0]['type_id'],'portals')
        cards=s.homeVideoContent()['list']
        self.assertEqual(len(cards),3)
        self.assertEqual(s.action('portal:yangshipin_replay')['web']['url'],'https://w.yangshipin.cn/video?type=0&vid=a0000864v3d')
        self.assertNotIn('web',s.action('portal:nba'))
        self.assertNotIn('web',s.action('cctv:'+URL))
        s.init('{"mode":"web"}')
        self.assertNotIn('youtube',[c['type_id'] for c in s.homeContent(False)['class']])
if __name__=='__main__': unittest.main()
