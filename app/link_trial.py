"""Prüfkatalog der angeschlossenen Generation. Getrennte Daten für jeden einzelnen Lauf."""
from pathlib import Path
from tempfile import TemporaryDirectory
from . import lab_store, providers
from .common import ensure,sim_time
from .manager_node import Node


class TestContext:
    """Ein zusätzlicher, kurzlebiger Kontext des Managers. Nur im authentisierten Kanal."""

    def __init__(self):
        self.temp=self.node=self.provider=None

    def suspend(self):
        if self.node:
            self.node.db.close()
            self.node=None
        if self.provider:
            self.provider.close()
            self.provider=None

    def close(self):
        self.suspend()
        if self.temp:
            self.temp.cleanup()
            self.temp=None

    def command(self,verb,d,emit):
        if verb=="trial.prepare":
            ensure(not self.provider)
            if not self.temp:self.temp=TemporaryDirectory(prefix="smg-manager-test-")
            self.provider=providers.LinkedBackend()
            return self.provider.callback_port
        if verb=="trial.connect":
            ensure(self.temp and self.provider and not self.node)
            self.provider.attach(d["port"],d["key"])
            with sim_time(**d["clock"]):
                self.node=Node(Path(self.temp.name)/"simulator.verwaltung.sqlite3",self.provider)
            return True
        if verb=="trial.suspend":
            self.suspend()
            return True
        if verb=="trial.end":
            self.close()
            return True
        ensure(verb=="trial.call" and self.node and d["action"]!="snapshot")
        return self.node.process(d["action"],d["body"],emit)


class Trial:
    """Simulatorseite des Prüfstands. Der Partnerprozess startet mit eigener Testdatenbank."""

    def __init__(self,hub):
        self.hub=hub
        self.partner=None
        self.path=None

    @property
    def connected(self):
        return self.hub.connected

    @property
    def alive(self):
        return bool(self.hub.alive and self.partner and self.partner.alive)

    def call(self,verb,emit=None,**data):
        return self.hub.call("trial.call",emit,action=verb,body=data)

    def __call__(self,path):
        from .lab import Gateway,clock
        if self.path is None:
            self.path=path
            lab_store.init(path)
        ensure(path==self.path and self.partner is None)
        callback=self.hub.call("trial.prepare")
        self.partner=providers.PartnerHost(lab_store.components(path)[2],callback)
        self.hub.call("trial.connect",port=self.partner.port,key=self.partner.key,clock=clock())
        return Gateway(path,trial=self)

    def close(self):
        if self.partner:
            try:
                if self.connected:self.hub.call("trial.suspend")
            finally:
                self.partner.close()
                self.partner=None

    def __enter__(self):
        return self

    def __exit__(self,*args):
        try:
            self.close()
        finally:
            if self.path and self.connected:self.hub.call("trial.end")
