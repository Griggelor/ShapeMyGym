"""Eigenständige Verwaltung mit gebundenem Partnerprofil und eigenem Testbestand."""
import http.client
import re
import threading
from contextlib import closing
from . import access, finance, providers, providers_wire as wire, wellpass_api, mollie_api, diagnostics as diag
from .common import AppError, ensure, one, now, audit
from .db import connect
from .server import Service, mount
from .partner_profile import Connections
from .partner_webhook import Receiver
from . import mollie_journal

_caller=threading.local()
SETTLED=('paid','refunded','returned')
ISSUES=(ValueError,TypeError,OSError,http.client.HTTPException,RecursionError,OverflowError)
OFF="Dieser Anbieter ist für diesen Standort im gewählten Profil nicht verfügbar."
RESTRICTED="Dieser Vorgang ist im Partnerprofil gesperrt. Für Störfälle das Studio-Labor starten."


def allowed(condition,message=RESTRICTED):
    ensure(condition,message,code="ACCESS_DENIED",status=403)


def _problem(exc,area):
    code="PROVIDER_MISMATCH" if isinstance(exc,ValueError) else "PROVIDER_UNAVAILABLE"
    if isinstance(exc,mollie_api.ApiError) and exc.code in diag.CODES:code=exc.code
    status=getattr(exc,"status",None)
    diag.event(area,"response",code,status=status if type(status) is int and 100<=status<=599 else None)


class PartnerService(Service):
    def __init__(self,path,config,webhook_port=None):
        mode=config["mode"]
        path=path.absolute()
        ensure(not path.is_symlink() and not path.parent.is_symlink(),"Partnerordner prüfen.")
        if mode=="local":
            ensure(path.exists()==(path.parent/"partner.sqlite3").exists(),
                   "Lokaler Testbestand unvollständig. Beide Dateien gemeinsam wiederherstellen.")
        hub=Connections(config,path.parent)
        try:
            super().__init__(path,demo=mode=="local" and not getattr(self,"db_profile",None),
                             profile=getattr(self,"db_profile",mode))
            self.backend=hub
            # Der Vorab-Commit des Wellpass-Journals gibt die SQLite-Sperre kurz
            # frei. Andere Aufrufe derselben Instanz warten vor BEGIN IMMEDIATE.
            # Die persistente Unklar-Markierung bleibt bei Antwortverlust bestehen.
            self._wellpass_requests=threading.Lock()
            self.links={}
            with closing(connect(self.path)) as db:
                self.studio=one(db,"SELECT value FROM meta WHERE key='profile.instance'")["value"]
            if hub.local or webhook_port is not None:
                ensure(hub.pay and (webhook_port is None or 1024<=webhook_port<=65535),
                       "Für den Empfang einen freien Port von 1024 bis 65535 und ein Mollie-Testprofil wählen.")
                hub.receiver=Receiver(self.receive,webhook_port or 0)
        except BaseException:
            hub.close()
            raise

    def request(self,session,op,data,*,member_deadline=None):
        if op in ("access.link","access.wpRecover","access.wpLookup","access.wpRfid","access.wpBenefit"):
            with self._wellpass_requests:
                return super().request(session,op,data)
        return super().request(session,op,data,member_deadline=member_deadline)

    def execute(self,db,token,op,d):
        # Nur die lokale Anfrage kennt die Sitzung. Sie gelangt weder in das
        # Fachobjekt noch in das Protokoll oder die Partnernachricht.
        if op.startswith("finance."):
            previous=getattr(_caller,'token',None)
            _caller.token=token
            try:return super().execute(db,token,op,d)
            finally:_caller.token=previous
        ans=super().execute(db,token,op,d)
        if op=="info":ans["partnerMode"]=self.backend.mode
        return ans

    def dispatch(self,db,ctx,op,d):
        site=ctx["site"]
        if op in ("state","finanz.page"):
            result=super().dispatch(db,ctx,op,d)
            result["partnerProfile"]=self.backend.status(site)
            paged="page" in result.get("finance",{})
            if paged:
                # Kanalbeträge gelten über alle Seiten, auch bei Teilkorrekturen.
                for aid,method in db.execute("""SELECT a.id,a.method FROM fin_attempts a
                    JOIN fin_invoices i ON i.id=a.invoice_id
                    JOIN meta m ON m.key='mollie.corrections.'||a.id
                    JOIN meta k ON k.key='mollie.id.'||a.id AND k.value!=''
                    WHERE i.site=? AND a.status='paid'""",(site,)):
                    channel="paypal" if method=="paypal" else "provider"
                    result["finance"]["summary"][channel]-=mollie_journal.total(mollie_journal.known(db,aid))
            for attempt in result.get("finance",{}).get("attempts",[]):
                if attempt["status"] not in SETTLED or not self._identity(db,attempt["id"]):
                    continue
                history=mollie_journal.known(db,attempt["id"])
                if ctx["role"] in finance.STAFF and site in self.backend.pay:
                    attempt["canReconcile"]=True
                    attempt["canCorrect"]=bool(self.backend.local and not history and attempt["status"]=="paid")
                    attempt["canReverse"]=bool(self.backend.local and mollie_journal.reversible(history))
                amount=mollie_journal.total(history)
                if amount:
                    attempt["correctionCent"]=amount
                    if not paged and attempt["status"]=="paid":
                        channel="paypal" if attempt["method"]=="paypal" else "provider"
                        result["finance"]["summary"][channel]-=amount
            if ctx["role"] in finance.STAFF:
                for a in result.get("finance",{}).get("attempts",[]):
                    if a["status"] in ("pending","unknown"):
                        a["noId"]=not self._identity(db,a["id"])
                        if (site,a["id"]) in self.links:a["checkout"]=self.links[site,a["id"]]
            return result
        if op.startswith("finance."):
            name=op[8:]
            if name=="mandateCheck":
                from . import mandate_api
                allowed(ctx["role"] in finance.STAFF and site in self.backend.mandates,OFF)
                if self.backend.local:
                    ensure(set(d)=={"scenario"} and d["scenario"] in mandate_api.SAMPLES)
                    customer,mandate=mandate_api.sample(site,d["scenario"])
                else:
                    ensure(set(d)=={"customer","mandate"},"Zwei Testkennungen angeben.")
                    customer,mandate=d["customer"],d["mandate"]
                db.commit()
                try:
                    result=mandate_api.check(self.backend.mandates[site],customer,mandate)
                except ISSUES as exc:
                    _problem(exc,"finance")
                    raise AppError("Testmandat nicht bestätigt. Kennungen, Standort und Verbindung prüfen.",
                                   code="MOLLIE_MANDATE") from None
                db.execute("BEGIN")
                self._reauthorize(db,ctx)
                diag.event("finance","response","MOLLIE_OK" if result["usable"] else "MOLLIE_MANDATE",
                           level="INFO" if result["usable"] else "WARN")
                return result
            if name in ("pay","start","probe","refresh"):
                return self._payment(db,ctx,name,d)
            allowed(name in ("export","run","rules","dispatch","dispute","release","cancel"))
            if name=="rules":allowed(str(d.get("automatic","0"))=="0")
            if name=="run":
                allowed(not one(db,"""SELECT 1 FROM fin_mandates m JOIN contracts c ON c.id=m.contract_id
                                 WHERE c.site=? AND m.revoked=''""",(site,)))
        if op.startswith("access."):
            action=op[7:]
            if action in ("wpLookup","wpRecover","wpExpiring","wpRfid","wpBenefit"):
                return self._wellpass(db,ctx,action,d)
            if action in ("issue","link","checkin"):
                c=access._contract(db,ctx,d.get("contract_id"))
                if c["kind"]=="epassi" and self.backend.aggregator:
                    from .aggregator_lab import account
                    saved=one(db,"SELECT reference FROM access_links WHERE site=? AND member_id=? AND network='epassi'",
                              (site,c["member_id"]))
                    ensure(not saved or saved["reference"]==account(site,c["member_id"]),
                           "Zuordnung zum Testkonto stimmt nicht. Bitte vor dem Einlass prüfen.",code="PARTNER_ACCOUNT")
                    with providers.use(self.backend.local,site):
                        return access.handle(db,ctx,action,d)
                if c["kind"] in access.PARTNERS:
                    allowed(c["kind"]=="wellpass" and site in self.backend.visits,OFF)
                if action=="link":return self._wellpass(db,ctx,action,d)
                if action=="checkin":
                    allowed(self.backend.local and c["kind"]=="wellpass")
                    with providers.use(self.backend.local,site):
                        return access.handle(db,ctx,action,d)
            if action in ("scan","kapri"):
                allowed(not d.get("clock") and d.get("scenario","normal")=="normal")
                if not self.backend.local:allowed(ctx["role"] in access.FRONT)
                if self.backend.aggregator:
                    with providers.use(self.backend.local,site):
                        return access.handle(db,ctx,action,d,partners=self.backend)
                return access.handle(db,ctx,action,d,partners=self.backend)
        if op=="backup" and self.backend.local:
            raise AppError("Im lokalen Partnerprofil beide Datenbanken nach Beenden gemeinsam kopieren.")
        return super().dispatch(db,ctx,op,d)

    def _wellpass(self,db,ctx,action,d):
        from . import wellpass_manager
        try:
            return wellpass_manager.handle(self,db,ctx,action,d)
        except AppError:
            raise
        except ISSUES as exc:
            _problem(exc,"access")
            raise wellpass_manager.failure(action,exc) from None

    @staticmethod
    def _identity(db,aid):
        row=one(db,"SELECT value FROM meta WHERE key=?",("mollie.id."+str(aid),))
        return row["value"] if row else None

    def receive(self,site,payment):
        """Nur zugeordnete Zahlungen abgleichen, einschließlich nachträglicher Korrekturen."""
        if site not in self.backend.pay:return 404
        ctx=dict(site=site,role="finance",user="Mollie-Status",member_id=None)
        with diag.trace(self.path,"finance.webhook") as t,closing(connect(self.path)) as db,db:
            db.execute("BEGIN IMMEDIATE")
            record=one(db,"""SELECT a.id,a.status FROM fin_attempts a
                           JOIN fin_invoices i ON i.id=a.invoice_id
                           JOIN meta m ON m.key='mollie.id.'||a.id
                           WHERE m.value=? AND i.site=?""",(payment,site))
            if not record:return 404
            if record["status"] in ("pending","unknown",*SETTLED):
                try:self._payment(db,ctx,"refresh",dict(attempt_id=record["id"]),webhook=True)
                except AppError:
                    db.rollback()
                    return 503
            t.record("finance","finish","OK",level="INFO")
            return 200

    def _reauthorize(self,db,ctx):
        # Sitzung, Kontoversion und Standort können sich während des Abrufs ändern.
        active=self.context(db,getattr(_caller,'token',None),ctx["site"])
        allowed(active["user"]==ctx["user"] and active["role"]==ctx["role"]
                and active["role"] in finance.STAFF and active["site"]==ctx["site"])

    @staticmethod
    def _reload(db,ctx,a):
        current,_=finance._attempt(db,ctx,a["id"])
        ensure(all(current[k]==a[k] for k in ("invoice_id","request_id","method","amount")),
               "Der Zahlungsauftrag hat sich geändert. Bitte den Stand neu prüfen.",
               code="PROVIDER_MISMATCH",status=409)
        return current

    def _bind(self,db,site,aid,pid):
        known=self._identity(db,aid)
        if known is None:
            mollie_journal.bind(db,site,aid,pid)
            return True
        ensure(known==pid,"Die Zahlung ist bereits anders zugeordnet.",code="PROVIDER_MISMATCH")
        return False

    @staticmethod
    def _unclear(db,ctx,current,result):
        # Ein schnellerer Abgleich darf durch einen späten Fehler nicht verloren gehen.
        if current["status"]=="pending":
            current=finance._finish(db,ctx,current["id"],"unknown")
        return dict(result,status=current["status"])

    def _payment(self,db,ctx,name,d,*,webhook=False):
        site=ctx["site"]
        allowed(site in self.backend.pay,OFF)
        allowed(ctx["role"] in finance.STAFF)
        client=self.backend.pay[site]
        create=name in ("pay","start")
        if create:
            ensure(set(d)<={"request_id","invoice_id","amount","method"} and d.get("method") in ("card","paypal"),
                   "Im Partnerprofil sind nur PayPal und Karte ohne manuelle Gebühr möglich.")
            ensure(type(d.get("request_id")) is str and re.fullmatch(r"[a-zA-Z0-9_-]{1,100}",d["request_id"]),
                   "Eine eindeutige Vorgangsnummer ist erforderlich.")
            existing=one(db,"SELECT id FROM fin_attempts WHERE request_id=?",(d["request_id"],))
            res=finance.handle(db,ctx,"start",d)
            if existing:return res
            aid=res["attempt_id"]
        else:
            allowed(name!="probe" or self.backend.local)
            ensure(set(d)<=({"attempt_id","result","amount"} if name=="probe" else {"attempt_id","payment_id"}))
            aid=finance.number(d.get("attempt_id"))
        a,i=finance._attempt(db,ctx,aid)
        ensure(a["request_id"] and a["method"] in ("card","paypal"),"Keine Zahlung dieses Profils.")
        ref=wire.signature([self.studio,site,a["request_id"]])
        order=mollie_api.Order(a["method"],ref,i["id"],a["amount"])
        result=dict(attempt_id=aid,invoice_id=i["id"],status=a["status"])
        if a["status"]=="failed":return result
        pid=self._identity(db,aid)
        settled=a["status"] in SETTLED
        if settled:
            ensure(pid and not create,"Dieser Vorgang hat keine Zuordnung im Partnerprofil.")
        if name=="probe" and "amount" in d:
            ensure(settled and d.get("result") in ("returned","refunded"))
            d=dict(d,amount=finance.number(d["amount"],1,a["amount"],field="amount"))
        if create:
            # Nur der INSERT-Gewinner versendet. Der dauerhafte Versuch sperrt den
            # Beleg auch bei Prozessabbruch vor, während oder nach dem POST.
            db.commit()
            try:
                created=client.create(order,"pay-"+ref,**self.backend.urls[site])
            except ISSUES as exc:
                _problem(exc,"finance")
                db.execute("BEGIN IMMEDIATE")
                self._reauthorize(db,ctx)
                return self._unclear(db,ctx,self._reload(db,ctx,a),result)
            db.execute("BEGIN IMMEDIATE")
            a=self._reload(db,ctx,a)
            pid=created.id
            try:
                first=self._bind(db,site,aid,pid)
            except AppError as exc:
                _problem(exc,"finance")
                self._reauthorize(db,ctx)
                return self._unclear(db,ctx,a,result)
            # Die geprüfte Zuordnung gehört zum bereits gesendeten Auftrag.
            # Bei Abmeldung bleibt sie für spätere Webhooks verfügbar. Ein POST
            # erzeugt weder eine Gutschrift noch eine bestätigte Zahlung.
            db.commit()
            db.execute("BEGIN IMMEDIATE")
            self._reauthorize(db,ctx)
            a=self._reload(db,ctx,a)
            if a["status"] not in ("pending","unknown"):
                return dict(result,status=a["status"])
            if created.status=="pending":
                if first and created.checkout and not self.backend.local:self.links[site,aid]=created.checkout
                return dict(result,status=a["status"])
        elif name=="probe":
            ensure(pid,"Zuerst den Status der Testzahlung abgleichen.")
            previous=mollie_journal.known(db,aid)
            if settled and d.get("result")=="refunded" and not previous:
                finance.check_refund(db,i["id"])
            db.commit()
            try:
                if settled:
                    mollie_journal.simulate(self.backend.local,site,order,previous,d)
                else:
                    ensure(d.get("result") in ("paid","failed"))
                    self.backend.simulate_result(site,order,d.get("result"))
                self.backend.receiver.simulate(site,pid)
            except ISSUES as exc:
                _problem(exc,"finance")
                raise AppError("Testzahlung nicht bestätigt. Bitte zuerst den Status abrufen.",
                               code="PROVIDER_MISMATCH") from None
            db.execute("BEGIN")
            self._reauthorize(db,ctx)
            return dict(result,status=self._reload(db,ctx,a)["status"])
        elif d.get("payment_id") is not None:
            ensure(not pid and type(d["payment_id"]) is str and re.fullmatch(r"tr_[a-zA-Z0-9_-]{1,128}",d["payment_id"]),
                   "Die Kennung einer noch nicht zugeordneten Zahlung muss mit tr_ beginnen.")
            pid=d["payment_id"]
        if self.backend.local and not pid:pid=wire.payment_id(ref)
        ensure(pid,"Kennung aus dem Test-Dashboard eingeben. Keine zweite Zahlung anlegen.")

        # GET samt Korrekturlisten und Detailabrufen außerhalb der Transaktion.
        # Bei überholten Korrekturen höchstens einmal nachlesen, nie erneut senden.
        for retry in (False,True):
            previous=mollie_journal.known(db,aid)
            before=self.links.get((site,aid))
            db.commit()
            try:
                payment,corrections=client.reconcile(order,pid,previous)
                ensure(payment.status in ("pending","unknown","paid","failed"))
                ensure(a["status"] not in SETTLED or payment.status=="paid")
            except ISSUES as exc:
                _problem(exc,"finance")
                if create:
                    db.execute("BEGIN IMMEDIATE")
                    self._reauthorize(db,ctx)
                    return self._unclear(db,ctx,self._reload(db,ctx,a),result)
                raise AppError("Zahlung nicht zugeordnet. Kennung, Anbieterstatus und Netz prüfen. Kein neuer Auftrag.",
                               code="PROVIDER_MISMATCH") from None
            db.execute("BEGIN IMMEDIATE")
            if not webhook:self._reauthorize(db,ctx)
            current=self._reload(db,ctx,a)
            self._bind(db,site,aid,pid)
            latest=mollie_journal.known(db,aid)
            if latest==previous or latest==corrections:
                previous=latest
                break
            ensure(not retry,"Zeitgleiche Korrektur. Den aktuellen Stand erneut abrufen.",
                   code="PROVIDER_MISMATCH",status=409)
            a=current

        state=current["status"]
        settled=state in SETTLED
        if state=="failed" or (settled and payment.status!="paid"):
            # Eine ausstehende oder doppelt zugestellte Antwort darf einen
            # bestätigten Stand weder zurücksetzen noch einen Checkout freigeben.
            ensure(payment.status in ("pending","unknown",state),
                   "Widersprüchliche Zahlungsbestätigung. Bitte den Beleg prüfen.",code="PROVIDER_MISMATCH")
            return dict(result,status=state)
        if payment.status!="pending" and not settled:
            state=finance._finish(db,ctx,aid,payment.status)["status"]
        if payment.status=="paid":
            state=mollie_journal.record(db,ctx,aid,previous,corrections)
            if not settled:
                bill=finance._inv(db,ctx,i["id"])
                if finance._balance(bill)<0 and not bill["review"]:
                    finance._update(db,i["id"],review=mollie_journal.CREDIT_REVIEW)
        if not payment.checkout or state in SETTLED or state=="failed":
            self.links.pop((site,aid),None)
        elif not self.backend.local and self.links.get((site,aid))==before:
            self.links[site,aid]=payment.checkout
        result["status"]=state
        audit(db,ctx,"finance.refresh",f"Vorgang {aid} · {result['status']}")
        return result


def build(path,config,port=0,webhook_port=None):
    return mount(PartnerService(path,config,webhook_port),port)
