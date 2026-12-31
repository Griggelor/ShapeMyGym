"""Vertragsproben mit reinem Speichertransport. Keine Schlüssel, Dienste oder echten Aufträge."""
import unittest
from app import mollie_api as api

PAY = "tr_Qx9wR3UgTp"
REFUND = "re_R91K4WS5"
WEBHOOK = "https://studio.example/payments/webhook"
RETURN = "https://studio.example/fertig"
CHECKOUT = "https://www.mollie.com/checkout/test-mode?token=GeheimProbe"
FORM = "application/x-www-form-urlencoded"
MONEY = {"currency": "EUR", "value": "9.90"}
META = {"reference": "smg-Tage-123", "invoice": 1}


def payment(**changed):
    p = dict(resource="payment", id=PAY, amount=MONEY, status="paid", mode="test",
             method="creditcard", metadata=META, profileId="pfl_AbC", description="ShapeMyGym 1",
             createdAt="2026-03-26T10:00:10+01:00", sequenceType="oneoff", _links={})
    p.update(changed)
    return p


def refund(**changed):
    r = dict(resource="refund", id=REFUND, mode="test", status="refunded", amount=MONEY,
             paymentId=PAY, createdAt="2026-03-26T10:00:30+01:00", metadata=None, _links={})
    r.update(changed)
    return r


class MollieAPI(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.order = api.Order("card", META["reference"], 1, 990)
        self.client = api.Client(self.send)

    def send(self, *args):
        self.calls.append(args)
        if isinstance(self.response, Exception):
            raise self.response
        return self.response

    def test_create_and_fetch_same_order_without_deriving_the_payment_id(self):
        self.response = (201, payment(status="open", _links={"checkout": {"href": CHECKOUT}}), False)
        result = self.client.create(self.order, "Key_X", webhook_url=WEBHOOK, redirect_url=RETURN)
        self.assertEqual((result.id, result.status, result.checkout), (PAY, "pending", CHECKOUT))
        self.assertNotIn("GeheimProbe", repr(result))
        self.assertEqual(self.calls, [("POST", "/v2/payments", {"Idempotency-Key": "Key_X"}, dict(
            amount=MONEY, description="ShapeMyGym 1", metadata=META, method="creditcard",
            webhookUrl=WEBHOOK, redirectUrl=RETURN))])
        hook = api.webhook_id(("id="+result.id).encode("ascii"), FORM)
        self.response = 200, payment(amountRefunded={"currency":"EUR", "value":"0.00"}), False
        self.assertEqual(self.client.get(self.order, hook).status, "paid")
        self.assertEqual(self.calls[1], ("GET", "/v2/payments/"+PAY, {}, None))

    def test_paypal_and_replay(self):
        order = api.Order("paypal", META["reference"], 1, 990)
        self.response = 201, payment(method="paypal"), True
        result = self.client.create(order, "key", webhook_url=WEBHOOK, redirect_url=RETURN)
        self.assertTrue(result.duplicate)
        self.assertEqual(self.calls[0][3]["method"], "paypal")
        self.assertNotIn("testmode", self.calls[0][3])

    def test_mandate_fields_only_on_recurring_request(self):
        order = api.Order("sepa", META["reference"], 1, 990)
        params = dict(webhook_url=WEBHOOK, customer_id="cst_123", mandate_id="mdt_123")
        data = payment(method="directdebit", customerId="cst_123", mandateId="mdt_123",
                       status="pending", sequenceType="recurring")
        self.response = 201, data, False
        p = self.client.create(order, "key", **params)
        self.assertEqual((p.status, p.provider_status), ("unknown", "pending"))
        self.assertEqual(self.calls[0][3], dict(description="ShapeMyGym 1", amount=MONEY,
            metadata=META, webhookUrl=WEBHOOK, customerId="cst_123", mandateId="mdt_123", sequenceType="recurring"))
        for key in ("mandateId", "customerId"):
            self.response = 201, dict(data, **{key: "x"}), False
            self.assertRaises(api.ApiError, self.client.create, order, "key", **params)

    def test_mode_profile_and_binding_must_match(self):
        for mode in ("live", "test"):
            client = api.Client(self.send, mode, profile_id="pfl_AbC")
            self.response = 200, payment(mode=mode), False
            self.assertEqual(client.get(self.order, PAY).status, "paid")
            for override in (dict(mode="test" if mode == "live" else "live"), dict(profileId="pfl_Other"),
                             dict(method="paypal"), dict(id=PAY+"x"), dict(resource="refund"),
                             dict(status="refunded"), dict(sequenceType="recurring"),
                             dict(metadata=dict(META, invoice=True)), dict(metadata=dict(META, invoice=1.0)),
                             dict(metadata=dict(META, reference="smg-Other")), dict(metadata={"invoice":1}),
                             dict(amount=dict(MONEY, currency="USD")), dict(amount=dict(MONEY, value="9.91")),
                             dict(amount=dict(MONEY, value=9.9)), dict(error="unknown")):
                self.response = 200, dict(payment(mode=mode), **override), False
                with self.subTest(mode=mode, changed=override):
                    self.assertRaises(api.ApiError, client.get, self.order, PAY)

    def test_statuses_and_full_corrections_only(self):
        for raw, status in (("open","pending"), ("pending","unknown"), ("authorized","pending"),
                            ("paid","paid"), ("expired","failed"), ("canceled","failed"), ("failed","failed")):
            self.response = 200, payment(status=raw), False
            result = self.client.get(self.order, PAY)
            self.assertEqual((result.status, result.provider_status), (status, raw))
        for field, status in (("amountRefunded", "refunded"), ("amountChargedBack", "returned")):
            self.response = 200, payment(**{field:MONEY}), False
            self.assertEqual(self.client.get(self.order, PAY).status, status)
            for partial in (dict(MONEY, value="0.01"), dict(MONEY, value="10.00"), None):
                self.response = 200, payment(**{field:partial}), False
                self.assertRaises(api.ApiError, self.client.get, self.order, PAY)
        for data in (payment(amountRefunded=MONEY, amountChargedBack=MONEY),
                     payment(status="open", amountChargedBack=MONEY)):
            self.response = 200, data, False
            self.assertRaises(api.ApiError, self.client.get, self.order, PAY)

    def test_refund_is_an_independent_object_with_own_state(self):
        self.response = 201, refund(status="queued"), False
        initial = self.client.refund(self.order, PAY, "unique-2")
        self.assertEqual(initial.status, "queued")
        path = "/v2/payments/" + PAY + "/refunds"
        self.assertEqual(self.calls, [("POST", path, {"Idempotency-Key":"unique-2"}, {"amount":MONEY})])
        for status in ("queued", "pending", "processing", "refunded", "failed", "canceled"):
            self.response = 200, refund(status=status), False
            result = self.client.get_refund(self.order, PAY, initial.id)
            self.assertEqual((result.id, result.payment_id, result.status), (REFUND, PAY, status))
            self.assertEqual(self.calls[-1], ("GET", path+"/"+REFUND, {}, None))
        for data in (refund(resource="payment"), refund(id="re_other"), refund(paymentId="tr_other"),
                     refund(status="paid"), refund(mode="live"), refund(amount=dict(MONEY, value="8.00"))):
            self.response = 200, data, False
            self.assertRaises(api.ApiError, self.client.get_refund, self.order, PAY, REFUND)

    def test_classic_webhooks_only_accept_a_single_form_field(self):
        for suffix in ("Ab3", "C"*22, "9876_A-L"):
            expected = "tr_"+suffix
            body = ("id=tr%5F"+suffix).encode()
            self.assertEqual(api.webhook_id(body, FORM+"; charset=UTF-8"), expected)
        for body in (b"", b"id=tr_", b"id=tr_OK&id=tr_NO", b"id=tr_OK&status=paid", b"id=tr_..",
                     b"id=tr_%0a", b"id=tr_a?status=paid", b"id=tr_abc%2Fdef", b"id=tr_%XX",
                     b"id=tr_\xff", b"status=tr_abc", b"id=tr_"+b"a"*513):
            self.assertRaises(api.ApiError, api.webhook_id, body, FORM)
        self.assertRaises(api.ApiError, api.webhook_id, b"id=tr_OK", "application/json")
        self.assertFalse(self.calls)

    def test_disallow_unsafe_checkout_targets(self):
        for target in ("https://www.mollie.com@outside.example/", "https://www.mollie.com.example/",
                       "https://www.mollie.com:7000/", "http://www.mollie.com/", "javascript:alert(1)",
                       "https://mollie.com\\@www.mollie.com", None):
            self.response = 201, payment(status="open", _links={"checkout":{"href":target}}), False
            self.assertRaises(api.ApiError, self.client.create, self.order, "k", webhook_url=WEBHOOK, redirect_url=RETURN)
        self.response = 201, payment(status="open"), False
        self.assertRaises(api.ApiError, self.client.create, self.order, "k", webhook_url=WEBHOOK, redirect_url=RETURN)

    def test_reject_invalid_requests_before_transport(self):
        for args in (("card","ref",True,900), ("card","ref",1,1.0), ("paypal","ref",2,0),
                     ("card","x\n",1,990), ("method","ref",1,990)):
            self.assertRaises(api.ApiError, api.Order, *args)
        for raw in ("", "tr_../x", "tr_x%2f", "tr_x#frag", "tr_x?y", "re_123"):
            self.assertRaises(api.ApiError, self.client.get, self.order, raw)
            self.assertRaises(api.ApiError, self.client.refund, self.order, raw, "key")
        for key in ("", "a\n", "a\r\nAuthorization", "x"*101):
            self.assertRaises(api.ApiError, self.client.refund, self.order, PAY, key)
        for url in ("http://example.test", "https://user@example.test/", "javascript:alert(1)"):
            self.assertRaises(api.ApiError, self.client.create, self.order, "k", webhook_url=url, redirect_url=RETURN)
        self.assertRaises(api.ApiError, self.client.create, self.order, "k", webhook_url=WEBHOOK, redirect_url=RETURN,
                          mandate_id="mdt_x")
        self.assertRaises(api.ApiError, self.client.create, api.Order("sepa","r",1,1), "x", webhook_url=WEBHOOK)
        self.assertFalse(self.calls)

    def test_no_blind_retry_and_no_raw_messages(self):
        for code in (301, 400, 401, 403, 404, 409, 422, 429, 500, 503):
            self.response = code, {"detail":"NotForLogs"}, False
            with self.assertRaises(api.ApiError) as err:
                self.client.get(self.order, PAY)
            self.assertEqual(err.exception.status, code)
            self.assertNotIn("NotForLogs", str(err.exception))
        for error in (TimeoutError("NotForLogs"), ValueError("NotForLogs")):
            self.response = error
            with self.assertRaises((api.ApiError, OSError)) as err:
                self.client.create(self.order, "same", webhook_url=WEBHOOK, redirect_url=RETURN)
            self.assertNotIn("NotForLogs", str(err.exception))
        self.assertEqual(len(self.calls), 12)
