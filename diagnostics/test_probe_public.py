import unittest
from datetime import datetime,timezone
from unittest.mock import patch
from diagnostics import probe_public as p

class TestProbe(unittest.TestCase):
    def test_nba_media(self):
        u='https://videos.nba.com/nba/pbp/media/2026/11/28/example.mp4'
        self.assertTrue(p.nba_media(u))
        self.assertFalse(p.nba_media(u+'?token=x'))
        self.assertFalse(p.nba_media('https://videos.nba.com.evil.test/nba/pbp/media/a.mp4'))
        self.assertEqual(p.assets({'resultSets':{'Meta':{'videoUrls':[{'lurl':u}]}}}),[u])
        self.assertEqual(p.assets({'resultSets':{'Meta':{'videoUrls':[{'lurl':u,'premium':True}]}}}),[])
    def test_bili_denial(self):
        with patch.object(p,'get_json',return_value={'code':-412}) as call:
            self.assertEqual(p.probe_bili()['status'],'api_code_-412')
            self.assertEqual(call.call_count,1)
    def test_restricted_no_play_request(self):
        with patch.object(p,'get_json',return_value={'code':0,'data':{'owner':{'name':'NBA'},'rights':{'pay':1},'cid':123}}) as call:
            self.assertEqual(p.probe_bili()['status'],'restricted_or_unknown_rights')
            self.assertEqual(call.call_count,1)
    def test_games_ended_only(self):
        d=datetime.now(timezone.utc).date().isoformat()
        game={'gameId':'0022600001','gameStatus':3,'gameDateEst':d,'awayTeam':{'teamTricode':'LAL'},'homeTeam':{'teamTricode':'GSW'}}
        x={'leagueSchedule':{'gameDates':[{'games':[game,{**game,'gameId':'0022600002','gameStatus':2}]}]}}
        self.assertEqual(len(p.games(x)),1)
    def test_plays_made_and_available(self):
        x={'actionNumber':4,'videoAvailable':1,'isFieldGoal':1,'shotResult':'Made','subType':'Dunk'}
        self.assertEqual(p.plays({'game':{'actions':[x,{**x,'actionNumber':5,'videoAvailable':0}]}})[0]['event_id'],4)
    def test_provider_original_backups(self):
        main='https://unapproved.test/file.mp4?secret=test'
        backup='https://upos-hz-mirrorakam.akamaized.net/file.mp4?token=test'
        self.assertEqual(p.original_choices({'url':main,'backup_url':[backup,backup]}),[main,backup])
        self.assertFalse(p.bili_media(main));self.assertTrue(p.bili_media(backup))
        self.assertNotIn('test',str(p.media_description(backup)))
        self.assertNotIn('path',p.media_description(backup))
        self.assertFalse(p.bili_media('https://upos-hz-mirrorakam.akamaized.net.evil.test/a.mp4'))
if __name__=='__main__':unittest.main()
