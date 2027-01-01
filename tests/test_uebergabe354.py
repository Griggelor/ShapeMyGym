"""Schreibfreie Planung, isolierter Pilotwechsel und nachträgliche Löschentscheidung."""
import unittest
from scripts import loeschprobe354, pilotprobe354
from scripts.archivreserve354 import MIB, plan
from app import archiv320


class Uebergabe(unittest.TestCase):
    def test_entfernte_hinweise(self):
        r=loeschprobe354.exercise()
        self.assertEqual((r["entfernteHinweise"],r["erhalteneHinweise"],r["gesperrteVersuche"]),(2,2,5))
        self.assertTrue(r["abbruchZurueckgerollt"])
        self.assertFalse(r["produktfreigabe"])

    def test_hin_und_zurueck(self):
        r=pilotprobe354.exercise()
        self.assertEqual((r["erkannteKonflikte"],r["uebergaben"],r["testzahlungenCent"]),(60,2,8980))
        self.assertFalse(r["externeQuelle"])

    def setUp(self):
        side=dict(archiv320._blank(),files=3,valid=3,tested=2,protected=2,review=1,
                  bytes=3*MIB,reviewBytes=MIB,freeBytes=80*MIB,
                  latest="2026-12-29T11:00:00Z",older="2026-12-28T11:00:00Z")
        self.r=dict(ok=True,code="OK",at="2026-12-30T12:00:00Z",durationMs=100,
                    missingBytes=0,requiredBytes=64*MIB,shortfallBytes=0,
                    sameDevice=False,source=side,target=dict(side))

    def test_reserve_und_gleicher_datentraeger(self):
        result=plan(self.r,16,1)
        self.assertTrue(result["platzUndZieleNachBericht"])
        self.assertFalse(result["loeschfreigabe"])
        self.r["target"]["freeBytes"]-=1
        decision=plan(self.r,16,64)
        self.assertEqual(decision["gruende"],["Zweitziel_RESERVE"])
        self.assertEqual(decision["ablagen"]["Zweitziel"]["fehlenBytes"],1)
        self.r["sameDevice"]=True
        decision=plan(self.r,16,64)
        self.assertIn("GEMEINSAMER_SPEICHER",decision["gruende"])
        self.assertEqual(decision["ablagen"]["Zentrale"]["bedarfBytes"],96*MIB)

    def test_dateigrenze_und_fehlendes_ziel(self):
        self.r["source"].update(files=4096,valid=4096,protected=4095)
        self.assertIn("Zentrale_DATEIGRENZE",plan(self.r,1,64)["gruende"])
        self.r.update(target=None,sameDevice=None,code="LOCAL",requiredBytes=0)
        self.assertIn("ZWEITZIEL_FEHLT",plan(self.r,1,64)["gruende"])
        for size in (True,0,-1,2**31):
            self.assertRaises(ValueError,plan,self.r,size,64)
        self.assertRaises(ValueError,plan,{},1,64)

    def test_abbruch_und_ausstehende_kopie(self):
        result=archiv320.preview("ungenutzt",cancel=lambda:True)
        self.assertIn("CANCELLED",plan(result,1,64)["gruende"])
        self.r.update(ok=False,code="LIMITED",missingBytes=2*MIB,requiredBytes=66*MIB)
        for side in ("source","target"):
            self.r[side].update(protected=3,review=0,reviewBytes=0)
        result=plan(self.r,16,64)
        self.assertIn("KOPIEN_FEHLEN",result["gruende"])
        self.assertEqual(result["ablagen"]["Zweitziel"]["fehlenBytes"],2*MIB)
