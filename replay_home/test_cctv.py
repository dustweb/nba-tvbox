import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from replay_home import cctv as c
URL='https://sports.cctv.com/2026/11/28/VIDE4gfSi3AWPxXZUypYYqgO261128.shtml'
HLS='https://hls.cntv.kcdnvip.com/asp/main.m3u8?maxbr=2048'
X={'url':URL,'title':'[NBA]NBA杯11月28日：湖人VS马刺','date':'2026-11-28','duration':6179,'kind':'long'}
def vod(seconds=6179,end=True):
    n=seconds//10
    return '#EXTM3U\n'+''.join('#EXTINF:10,\nseg%d.ts\n'%i for i in range(n))+('#EXTINF:%d,\nlast.ts\n'%(seconds%10) if seconds%10 else '')+('#EXT-X-ENDLIST\n' if end else '')
class Tests(unittest.TestCase):
    def test_only_long_game_candidates(self):
        self.assertEqual(len(c.candidates({'items':[X,X,{**X,'title':X['title']+' 集锦'}, {**X,'duration':100}]})),1)
        self.assertEqual(c.candidates({'items':None}),[])
    def test_finite_duration(self):
        self.assertEqual(c.manifest(HLS,6179,lambda u:vod())['duration'],6179)
        for body in [vod(120),vod(end=False),vod().replace('#EXTM3U','#EXTM3U\n#EXT-X-KEY:METHOD=AES-128,URI="key"'),vod().replace('seg0.ts','https://evil.test/seg.ts')]:
            with self.assertRaises(ValueError):c.manifest(HLS,6179,lambda u:body)
    def test_advertised_variant(self):
        bodies={HLS:'#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=800000\noriginal.m3u8\n','https://hls.cntv.kcdnvip.com/asp/original.m3u8':vod()}
        self.assertEqual(c.manifest(HLS,6179,bodies.__getitem__)['url'],'https://hls.cntv.kcdnvip.com/asp/original.m3u8')
    def test_origin(self):
        for u in ('https://hls.cntv.kcdnvip.com.evil.test/x.m3u8','http://hls.cntv.kcdnvip.com/x.m3u8','https://127.0.0.1/x.m3u8'):
            self.assertFalse(c.media_origin(u))
    def test_refusal_stops(self):
        s=c.Spider()
        with patch.object(s,'items',return_value=[X]),patch.object(c,'validate',side_effect=HTTPError(HLS,403,'denied',None,None)) as v:
            self.assertEqual(s.playerContent('',URL,[])['url'],'')
            self.assertEqual(s.playerContent('',URL,[])['url'],'')
            self.assertEqual(v.call_count,1)
    def test_no_web(self):
        s=c.Spider()
        with patch.object(s,'items',return_value=[X]),patch.object(c,'validate',return_value={'url':HLS,'duration':6179}):
            self.assertIn('本地',s.detailContent([URL])['list'][0]['vod_play_from'])
            self.assertEqual(s.playerContent('',URL,[])['url'],HLS)
            self.assertEqual(s.playerContent('','unknown',[])['url'],'')
    def test_hls_field_shapes_and_whitespace(self):
        self.assertEqual(c.choose_hls({'hls_url':' \n'+HLS+' \r\n'}),HLS)
        self.assertEqual(c.choose_hls({'data':{'video':{'hls_url':HLS}}}),HLS)
        self.assertEqual(c.choose_hls({'hls_url':'','video':{'hls_url':HLS}}),HLS)
    def test_diagnostic_no_signed_url(self):
        with self.assertRaises(c.HlsSelectionError) as got:
            c.choose_hls({'hls_url':'https://unknown.example/video.m3u8?token=secret'})
        e=got.exception
        self.assertEqual(e.code,'hls_origin_not_approved')
        self.assertEqual(e.description['host'],'unknown.example')
        self.assertNotIn('secret',c.diagnostic_label(e))
        self.assertNotIn('/video.m3u8',str(e.description))
        with self.assertRaises(c.HlsSelectionError) as got:c.choose_hls({'hls_url':'http://hls.cntv.kcdnvip.com/video.m3u8'})
        self.assertEqual(got.exception.code,'hls_http_not_supported')
    def test_nested_restrictions(self):
        data={'status':'001','duration':6179,'data':{'video':{'hls_url':HLS,'drm':True}}}
        import json
        with patch.object(c,'read_text',side_effect=['var guid = "'+'a'*32+'";',json.dumps(data)]):
            with self.assertRaisesRegex(ValueError,'provider_restricted'):c.fetch_metadata(X)
    def test_verified_new_cdn_exact_host(self):
        u='https://hls.cntv.cdn20.com/original.m3u8?token=fixture'
        self.assertEqual(c.choose_hls({'hls_url':u}),u)
        self.assertTrue(c.media_origin('https://hls.cntv.cdn20.com/segment.ts'))
        self.assertFalse(c.media_origin('https://other.cdn20.com/a.m3u8'))
        self.assertFalse(c.media_origin('https://hls.cntv.cdn20.com.evil.test/a.m3u8'))
        self.assertFalse(c.media_origin('http://hls.cntv.cdn20.com/a.m3u8'))
        self.assertEqual(c.manifest(u,6179,lambda x:vod())['duration'],6179)
    def test_unapproved_segment_origin_sanitized(self):
        with self.assertRaises(c.HlsSelectionError) as got:
            c.manifest(HLS,6179,lambda u:vod().replace('seg0.ts','https://other.cdn20.com/secret.ts?token=fixture'))
        self.assertEqual(got.exception.code,'manifest_origin_not_approved')
        self.assertNotIn('fixture',c.diagnostic_label(got.exception))
        self.assertNotIn('/secret.ts',str(got.exception.description))
    def test_device_lxdns_exact_host(self):
        u='https://hls.cntv.lxdns.com/asp/hls/main/original.m3u8?maxbr=2048'
        self.assertEqual(c.choose_hls({'hls_url':u}),u)
        self.assertEqual(c.manifest(u,6179,lambda x:vod())['url'],u)
        self.assertFalse(c.media_origin('https://unknown.lxdns.com/a.m3u8'))
        self.assertFalse(c.media_origin('https://hls.cntv.lxdns.com.evil.test/a.m3u8'))
        self.assertFalse(c.media_origin('http://hls.cntv.lxdns.com/a.m3u8'))
    def test_relative_segments_follow_actual_manifest_redirect(self):
        final='https://hls.cntv.lxdns.com/actual/path/manifest.m3u8'
        result=c.manifest(HLS,6179,lambda u:(final,vod()),include_segments=True)
        self.assertEqual(result['url'],final)
        self.assertEqual(result['_segment_urls'][0],'https://hls.cntv.lxdns.com/actual/path/seg0.ts')
        with self.assertRaises(c.HlsSelectionError):
            c.manifest(HLS,6179,lambda u:('https://unapproved.test/a.m3u8',vod()))
    def test_lxdns_real_refusal_not_bypassed(self):
        u='https://hls.cntv.lxdns.com/original.m3u8'
        s=c.Spider()
        with patch.object(s,'items',return_value=[X]),patch.object(c,'resolve',return_value=(u,6179)),patch.object(c,'read_text',side_effect=HTTPError(u,403,'refused',None,None)) as read:
            self.assertIn('http_403',s.playerContent('',URL,[])['msg'])
            self.assertEqual(s.playerContent('',URL,[])['url'],'')
            self.assertEqual(read.call_count,1)
if __name__=='__main__':unittest.main()
