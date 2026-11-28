import unittest,json
from datetime import datetime,timezone
from unittest.mock import patch
from types import SimpleNamespace
from scripts import newsroom
from spider import official_clips

URL='https://cdn.nba.com/manage/2026/11/open-clip.mp4'
SOURCE='https://www.nba.com/jazz/news/film-study-example'
DAY=datetime.now(timezone.utc).date().isoformat()
HTML='<meta property="article:published_time" content="'+DAY+'T00:00:00Z"><article><video controls><source src="'+URL+'" type="video/mp4"></video></article>'

class TestNewsroom(unittest.TestCase):
    def test_visible_source_only(self):
        rows=newsroom.extract(HTML,SOURCE,label='比赛分析')
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['url'],URL)
        self.assertEqual(rows[0]['date'],DAY)
        self.assertEqual(rows[0]['source'],SOURCE)
        self.assertEqual(newsroom.extract('<script>var video="'+URL+'";</script>',SOURCE,DAY),[])
        self.assertEqual(newsroom.extract('<source src="'+URL+'">',SOURCE,DAY),[])
        self.assertEqual(newsroom.extract(HTML.replace(URL,URL+'?token=abc'),SOURCE),[])
    def test_restriction_and_date(self):
        self.assertEqual(newsroom.extract('<meta name="isAccessibleForFree" content="false">'+HTML,SOURCE),[])
        self.assertEqual(newsroom.extract(HTML.replace(DAY,'2000-01-01'),SOURCE),[])
    def test_index_verified_only(self):
        x=newsroom.extract(HTML,SOURCE)[0]
        x.update(status='decode_ok',frames=12,checked_at=datetime.now(timezone.utc).isoformat())
        self.assertTrue(official_clips.verified(x));self.assertTrue(official_clips.recent(x))
        s=official_clips.Spider();s.init('{"index_url":"https://example.org/index.json"}')
        class Response:
            def __enter__(self):return self
            def __exit__(self,*a):pass
            def read(self,n):return json.dumps({'items':[x,{**x,'id':'blocked','status':'http_403'}]}).encode()
        with patch.object(official_clips,'urlopen',return_value=Response()):
            self.assertEqual(s.categoryContent('recent',1,False,{})['total'],1)
            self.assertEqual(s.playerContent('',x['id'],[])['url'],URL)
            self.assertEqual(s.playerContent('','blocked',[])['url'],'')
            self.assertNotIn('action',s.detailContent([x['id']])['list'][0])
    def test_no_untrusted_origins(self):
        self.assertFalse(official_clips.valid_source('https://www.nba.com.evil.example/news/a'))
        self.assertFalse(official_clips.valid_media('https://cdn.nba.com/manage/2026/11/test.mp4?token=123'))
if __name__=='__main__':unittest.main()
