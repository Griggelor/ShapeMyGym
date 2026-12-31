"""Echte Dateiwiederherstellung in getrennten temporären Ordnern."""
from pathlib import Path
import tempfile
import unittest
import shutil
import restore
from app.server import Service


class SimRestore(unittest.TestCase):
    def setUp(self):
        f=tempfile.TemporaryDirectory()
        self.addCleanup(f.cleanup)
        self.slot=Path(f.name)/'spiel-4.sqlite3'
        self.s=Service(self.slot,simulator=True)
        self.login()

    def login(self):
        self.token=self.s.request('','login',{'login':'admin'})['session']

    def call(self,op,**d):
        return self.s.request(self.token,op,dict(d,_site='Nord'))

    def test_backup_copies_room_closes_channel_rejects_repeated_scan(self):
        self.call('sim.config',config={'bridge':True})
        req=dict(request_id='backup-card-test',action='visit',params={'contract_id':4})
        self.call('sim.action',**req)
        qr=self.call('access.issue',contract_id=1)['token']
        snap=self.slot.parent/'Sicherungen'/self.call('backup')['name']
        self.call('sim.action',request_id='leave-before-reset',action='exit',params={'member_id':4})
        self.assertTrue(restore.restore_backup(self.slot,snap).exists())
        self.s=Service(self.slot,simulator=True)
        self.login()
        state=self.call('sim.state')
        self.assertFalse(state['config']['bridge'])
        self.assertEqual(state['inside'][0]['member_id'],4)
        self.assertTrue(self.call('sim.action',**req)['duplicate'])
        self.assertEqual(self.call('access.scan',token=qr)['decision'],'denied')

    def test_no_cross_slot_and_no_manager_mode(self):
        snap=restore.create_backup(self.slot)
        for stem in ('spiel-3','studio'):
            new=snap.with_name(stem+'-alias.sqlite3')
            shutil.copyfile(snap,new)
            target=self.slot.with_name(stem+'.sqlite3')
            with self.assertRaises(ValueError):restore.restore_backup(target,new)
            self.assertFalse(target.exists())
        with self.assertRaises(ValueError):Service(self.slot)
        demo=self.slot.with_name('studio.sqlite3')
        Service(demo)
        with self.assertRaises(ValueError):Service(demo,simulator=True)

    def test_custom_revision_and_isolation(self):
        seq=[dict(action='visit',number=4,scenario='no_contact',expect='no_contact'),
             dict(action='resolve_failed',number=4,expect='visits_10')]
        self.assertIn('visits_10',self.call('sim.custom_catalog')['expectations'])
        initial=self.call('sim.state')
        self.assertTrue(self.call('sim.custom',revision=0,steps=seq)['passed'])
        self.assertEqual(initial,self.call('sim.state'))
        self.call('sim.config',config={'alias':'Test 2'})
        with self.assertRaises(ValueError):self.call('sim.custom',revision=0,steps=seq)
