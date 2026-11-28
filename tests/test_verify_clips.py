import json,unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
from scripts import verify_clips as v
from spider import official_clips

class TestVerifiedClips(unittest.TestCase):
    def test_allowlist(self):
        url=official_clips.CLIPS[0]['url']
        self.assertTrue(v.allowed(url))
        for x in [url+'?token=abc',url+'#foo','https://example.org/a.mp4','https://cdn.nba.com/other/a.mp4']:
            self.assertFalse(v.allowed(x))
    def test_playlist_only_decode_success(self):
        url=official_clips.CLIPS[0]['url']
        text=v.playlist([{'title':'测试','status':'decode_ok','url':url},{'title':'失败','status':'decode_failed','url':url},{'title':'非法','status':'decode_ok','url':'https://example.org/a.mp4'}])
        self.assertTrue(text.startswith('#EXTM3U\n'))
        self.assertEqual(text.count(url),1);self.assertNotIn('失败',text);self.assertNotIn('example.org',text)
    def test_decode_requires_real_frames(self):
        url=official_clips.CLIPS[0]['url']
        with patch.object(v.shutil,'which',return_value='/usr/bin/ffmpeg'),patch.object(v.subprocess,'run',return_value=SimpleNamespace(returncode=0,stdout='frame=0\nprogress=end\n')):
            self.assertEqual(v.decode(url)['status'],'decode_failed')
        with patch.object(v.shutil,'which',return_value='/usr/bin/ffmpeg'),patch.object(v.subprocess,'run',return_value=SimpleNamespace(returncode=0,stdout='frame=12\nprogress=end\n')):
            self.assertEqual(v.decode(url)['status'],'decode_ok')
    def test_published_test_configs(self):
        root=Path(__file__).resolve().parents[1]
        for name,prefix in [('mp4-test.json',''),('mp4-test-proxy.json','https://gh-proxy.com/'),('mp4-test-ghfast.json','https://ghfast.top/')]:
            d=json.loads((root/name).read_text(encoding='utf-8'))
            self.assertEqual(d['sites'],[])
            self.assertEqual(d['lives'][0]['url'],prefix+'https://raw.githubusercontent.com/dustweb/nba-tvbox/main/data/verified-clips.m3u')
if __name__=='__main__':unittest.main()
