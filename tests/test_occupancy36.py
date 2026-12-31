"""Keine Personenkennung. Zeitraum, Messlücken und Qualität explizit prüfen."""
import unittest
from app.common import AppError
from tests import test_operations36


class Meter(unittest.TestCase):
    def setUp(self):
        fixture = test_operations36.Operations()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        self.call = fixture.call

    def snapshot(self,month="2026-12",**kw):
        return self.call(month=month,**kw)["kpi"]["occupancy"]

    def sample(self,t,n,p,c):
        return dict(start=t,minutes=n,people=p,capacity=c)

    def test_change_in_capacity_peak_gap_and_average(self):
        self.assertIsNone(self.snapshot()["rate"])
        self.call("occupancy",samples=[self.sample("2026-12-05T05:30+01:00",30,10,20),
                                      self.sample("2026-12-05T06:00+01:00",10,8,4),
                                      self.sample("2026-12-05T07:00+01:00",10,0,10)])
        s=self.snapshot()
        self.assertEqual((s["minutes"],s["peopleMinutes"],s["slotMinutes"]),(50,380,740))
        self.assertEqual((s["rate"],s["average"],s["peak"],s["overMinutes"]),(51.4,7.6,10,10))
        self.assertEqual(s["hours"][4:9],[None,50.0,200.0,0.0,None])
        self.assertEqual(self.snapshot(user="technik"),s)
        self.assertFalse(self.snapshot(site="Sued")["minutes"])

    def test_dst_fall_merge_and_spring_missing_hour(self):
        self.call("occupancy",samples=[self.sample("2026-10-25T02:00+02:00",60,2,4),
                                      self.sample("2026-10-25T02:00+01:00",60,3,4),
                                      self.sample("2026-03-29T01:00+01:00",120,1,4)])
        self.assertEqual(self.snapshot("2026-10")["hours"][1:4],[None,62.5,None])
        self.assertEqual(self.snapshot("2026-03")["hours"][1:4],[25.0,None,25.0])
        self.assertEqual(self.snapshot("2026-10")["peakAt"],"2026-10-25T02:00+01:00")

    def test_month_boundary_duplicate_conflict_is_atomic(self):
        a = self.sample("2026-11-30T22:30Z",60,2,3)
        self.call("occupancy",samples=[a])
        self.assertTrue(self.call("occupancy",samples=[a])["duplicate"])
        self.assertEqual(self.snapshot("2026-11")["minutes"],30)
        with self.assertRaises(AppError):
            self.call("occupancy",samples=[self.sample("2026-12-02T03:00Z",5,0,3),dict(a,people=3)])
        self.assertEqual(self.snapshot()["minutes"],30)

    def test_counter_rejects_bad_readings_and_service(self):
        a=self.sample("2026-12-01T04:30Z",1,2,4)
        for kw in [dict(start="2026-12-01T05:30"),dict(start="2026-13-05T04:02Z"),
                   dict(start="2026-12-27T09:00+01:00"),dict(minutes=0),dict(people=-1),
                   dict(member_id=4),dict(capacity=True),dict(people=0.1)]:
            with self.subTest(kw=kw),self.assertRaises(AppError):
                self.call("occupancy",samples=[dict(a,**kw)])
        with self.assertRaises(AppError):
            self.call("occupancy",samples=[a],user="service")
        self.assertFalse(self.snapshot()["minutes"])
