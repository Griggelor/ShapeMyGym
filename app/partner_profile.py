"""Verbindliche Auswahl vor dem Öffnen einer isolierten Verwaltungsdatenbank."""
import http.client
import json
import os
import re
import ssl
from pathlib import Path
from urllib.parse import urlsplit
from . import mandate_api, mollie_api, wellpass_api, providers, providers_wire as wire
from .common import AppError, SITES, ensure, strict_json
from .diagnostics import measured_request

HOSTS={"mollie":"api.mollie.com","wellpass":"mms.api.ed.ts.egym.coffee"}
MAX_RESPONSE=512*1024
MISMATCH="Anbieterantwort passt nicht zum Testprofil. Vorgang vor einer Wiederholung prüfen."


def settings(path):
    try:
        path=Path(path)
        ensure(path.stat().st_size<=8192)
        data=strict_json(path.read_bytes())
        ensure(type(data) is dict and type(data.get("version")) is int and data["version"]==1)
    except (OSError,ValueError,TypeError):
        raise AppError("Partnerprofil fehlt oder hat ein ungültiges Format.",code="START_MODE") from None
    if data in ({"version":1,"mode":"local"},{"version":1,"mode":"local","aggregator":"magicline"}):
        return data
    ensure(data.get("mode")=="sandbox" and set(data)=={"mode","version","sites"},
           "Nur die Profile local und sandbox sind verfügbar. Produktivbetrieb ist gesperrt.",code="START_MODE")
    sites=data["sites"]
    ensure(type(sites) is dict and set(sites)==set(SITES) and any(sites.values()) and all(
           type(row) is list and all(type(x) is str and x in HOSTS for x in row) and len(set(row))==len(row)
           for row in sites.values()),"Standorte und Testanbieter im Partnerprofil prüfen.",code="START_MODE")
    return data


def _url(value):
    ensure(mollie_api._https(value) and not urlsplit(value).query
           and not urlsplit(value).hostname.endswith((".invalid",".localhost",".local"))
           and re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?[.])+[a-z]{2,63}",urlsplit(value).hostname),
           "Eigene HTTPS-Adressen für Rückkehr und Webhook ohne Zugangsdaten oder Suchparameter eintragen.",
           code="START_MODE")
    return value


def _key_ok(name,key):
    pattern=r"test_[a-zA-Z0-9]{10,100}" if name=="mollie" else r"[!-~]{8,512}"
    return (name in HOSTS and type(key) is str and re.fullmatch(pattern,key)
            and not key.lower().startswith("live_"))


class HTTPS:
    """Nur die zwei fest hinterlegten Testdienste. Keine Proxys oder Weiterleitungen."""
    def __init__(self,name,key):
        ensure(_key_ok(name,key),"Ungültiger Testschlüssel.",code="START_MODE")
        self.name=name
        self._key=key

    @measured_request
    def __call__(self,method,path,headers,body):
        ensure(type(path) is str and type(headers) is dict)
        if self.name=="mollie":
            ensure((method=="POST" and type(body) is dict and path=="/v2/payments" and set(headers)=={"Idempotency-Key"}
                    and re.fullmatch("pay-[a-f0-9]{64}",headers["Idempotency-Key"])) or
                   (method=="GET" and body is None and (mollie_api.read_path(path) or mandate_api.ROUTE.fullmatch(path))
                    and not headers))
            headers={**headers,"Authorization":"Bearer "+self._key}
        else:
            ensure(headers=={"x-api-key":self._key} and wellpass_api.permitted(method,path,body))
        headers={**headers,"Accept":"application/json","User-Agent":"ShapeMyGym/0.4 (integration test)"}
        if body is not None:
            headers["Content-Type"]="application/json"
            body=json.dumps(body,allow_nan=False,separators=(",",":")).encode()
        conn=http.client.HTTPSConnection(HOSTS[self.name],port=443,timeout=1.6 if self.name=="wellpass" else 10,
                                         context=ssl.create_default_context())
        try:
            conn.request(method,path,body,headers)
            res=conn.getresponse()
            ensure(200<=res.status<300 or 400<=res.status<600,MISMATCH)
            if self.name=="wellpass" and method=="PUT" and res.status in (200,204):
                ensure(res.getheader("Content-Length") in (None,"0") and not res.read(1),MISMATCH)
                return res.status,None,res.getheader("Idempotent-Replayed","").lower()=="true"
            mime=res.getheader("Content-Type","").split(";")[0].strip().lower()
            ensure(mime in ("application/json","application/hal+json","application/problem+json"),MISMATCH)
            length=res.getheader("Content-Length")
            ensure(length is None or re.fullmatch("[0-9]{1,7}",length) and int(length)<=MAX_RESPONSE,MISMATCH)
            raw=res.read(MAX_RESPONSE+1)
            ensure(len(raw)<=MAX_RESPONSE and (length is None or len(raw)==int(length)),MISMATCH)
            result=strict_json(raw)
            listed=(self.name=="wellpass" and method=="GET" and res.status==200 and
                    (path.endswith("/rfids") or path.startswith(wellpass_api.ACCOUNTS+"/corporate-fitness?")))
            ensure(type(result) is (list if listed else dict),MISMATCH)
            return res.status,result,res.getheader("Idempotent-Replayed","").lower()=="true"
        finally:
            conn.close()


class Connections:
    """Nur das Labor darf einen Störfall vorgeben. Die Fachadapter erhalten keine Steuer-URL."""
    def __init__(self,config,folder):
        self.mode=config["mode"]
        self.aggregator=self.mode=="local" and config.get("aggregator")=="magicline"
        self.pay={}
        self.mandates={}
        self.visits={}
        self.urls={}
        self.local=None
        self.receiver=None
        if self.mode=="local":
            self.local=providers.Backend(Path(folder)/"partner.sqlite3")
            for site in SITES:
                self.pay[site]=self.local.mollie_client(site)
                self.mandates[site]=mandate_api.local_sender(self.local,site)
                self.visits[site]=self.local.wellpass_client(site)
                self.urls[site]=dict(redirect_url=wire.REDIRECT,webhook_url=wire.WEBHOOK)
        else:
            ensure(self.mode=="sandbox","Produktivbetrieb ist gesperrt.",code="START_MODE")
            seen=set()
            for site in SITES:
                prefix="SHAPEMYGYM_"+site.upper()+"_"
                for name in config["sites"][site]:
                    keyname=prefix+name.upper()+"_TEST_KEY"
                    key=os.environ.get(keyname,"")
                    ensure(_key_ok(name,key),
                           f"{keyname} fehlt oder ist kein gültiger Testschlüssel.",code="START_MODE")
                    ensure(key not in seen,"Für jeden Standort und Anbieter eigene Testschlüssel verwenden.",code="START_MODE")
                    seen.add(key)
                    send=HTTPS(name,key)
                    if name=="mollie":
                        self.urls[site]={opt:_url(os.environ.get(prefix+"MOLLIE_"+opt.upper(),""))
                                         for opt in ("webhook_url","redirect_url")}
                        self.pay[site]=mollie_api.Client(send,mode="test")
                        self.mandates[site]=send
                    elif name=="wellpass":
                        self.visits[site]=wellpass_api.Client(send,key)
                    else:
                        raise AppError("Unbekannter Anbieter.",code="START_MODE")

    def status(self,site):
        result=dict(mode=self.mode,mollie=site in self.pay,wellpass=site in self.visits)
        if self.aggregator:result["aggregator"]="magicline"
        return result

    def simulate_result(self,site,order,target):
        ensure(self.local and target in ("paid","failed"),"Ein Testausgang ist nur lokal möglich.",
               code="ACCESS_DENIED",status=403)
        data=dict(txn=order.reference,invoice=order.invoice,amount=order.cents,currency="EUR",
                  fee=0,prior="pending",target=target)
        self.local._control("/v1/outcome",dict(v=1,op="finish",provider=order.method,site=site,
                 id=wire.signature([site,order.reference,"finish"]),data=data,delivery="lost"))

    def close(self):
        if self.receiver:self.receiver.close()
        if self.local:self.local.close()
