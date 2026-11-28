import unittest
from urllib.parse import urlsplit
from spider import official_clips as clips

class TestOfficialClips(unittest.TestCase):
    def test_native_only(self):
        s=clips.Spider(); s.init()
        for item in s.homeVideoContent()['list']:
            self.assertNotIn('action',item)
            detail=s.detailContent([item['vod_id']])['list'][0]
            ident=detail['vod_play_url'].split('$')[1]
            play=s.playerContent('',ident,[])
            self.assertEqual(play['parse'],0)
            self.assertEqual(play['jx'],0)
            self.assertEqual(urlsplit(play['url']).hostname,'cdn.nba.com')
            self.assertTrue(play['url'].endswith('.mp4'))
            self.assertIn('非全场',item['vod_remarks'])
        self.assertEqual(s.playerContent('','https://example.org/video.mp4',[])['url'],'')
    def test_public_provenance(self):
        for clip in clips.CLIPS:
            self.assertEqual(urlsplit(clip['source']).hostname,'www.nba.com')
            self.assertTrue(urlsplit(clip['source']).path.startswith('/news/'))
if __name__=='__main__':unittest.main()
