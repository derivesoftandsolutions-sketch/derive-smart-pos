import json

from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.test import TestCase, override_settings

from dsp_audit.django_app.models import AuditEntry
from dsp_audit.django_app.sink import record


@override_settings(ROOT_URLCONF="dsp_audit.tests.urls")
class AuditAppTests(TestCase):
    def test_entries_chain_and_verify(self):
        for i in range(5):
            record("demo.step", actor_id="u1", actor_name="owner", detail={"i": i})
        self.assertEqual([e.seq for e in AuditEntry.objects.all()], [1, 2, 3, 4, 5])
        call_command("audit_verify")

    def test_a_row_edited_in_the_database_is_found(self):
        for i in range(4):
            record("demo.step", detail={"i": i})
        with connection.cursor() as c:
            c.execute("UPDATE audit_auditentry SET action = 'demo.changed' WHERE seq = 2")
        with self.assertRaises(CommandError) as ctx:
            call_command("audit_verify")
        self.assertIn("entry 2", str(ctx.exception))

    def test_a_row_deleted_in_the_database_is_found(self):
        for i in range(4):
            record("demo.step", detail={"i": i})
        with connection.cursor() as c:
            c.execute("DELETE FROM audit_auditentry WHERE seq = 2")
        with self.assertRaises(CommandError):
            call_command("audit_verify")

    def test_old_rows_cannot_be_changed_or_deleted_by_the_app(self):
        e = record("demo.step")
        e.action = "other"
        with self.assertRaises(RuntimeError):
            e.save()
        with self.assertRaises(RuntimeError):
            e.delete()

    def test_secrets_never_reach_the_log(self):
        e = record("user.created", detail={"password": "hunter2", "role": "cashier", "pin": "1234"})
        self.assertEqual(e.detail, {"password": "[hidden]", "role": "cashier", "pin": "[hidden]"})
        self.assertNotIn("hunter2", json.dumps(self.client.get("/api/audit/entries/").json()))

    def test_list_filters_and_limit(self):
        record("auth.login", actor_id="a")
        record("auth.login_failed", actor_id="b")
        record("user.created", actor_id="a")
        body = self.client.get("/api/audit/entries/?action=auth.").json()
        self.assertEqual({e["action"] for e in body["entries"]}, {"auth.login", "auth.login_failed"})
        self.assertEqual(len(self.client.get("/api/audit/entries/?actor=a").json()["entries"]), 2)
        self.assertEqual(len(self.client.get("/api/audit/entries/?limit=1").json()["entries"]), 1)
        self.assertEqual(self.client.get("/api/audit/entries/?before=abc").status_code, 400)
        self.assertEqual(self.client.get("/api/audit/entries/").json()["entries"][0]["seq"], 3)  # newest first

    def test_verify_endpoint(self):
        record("demo.step")
        body = self.client.get("/api/audit/verify/").json()
        self.assertTrue(body["ok"])
        self.assertEqual(body["checked"], 1)
