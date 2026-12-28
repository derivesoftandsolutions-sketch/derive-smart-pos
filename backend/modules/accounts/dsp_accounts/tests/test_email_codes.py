import re

from django.core import mail
from django.core.cache import cache
from django.test import SimpleTestCase, override_settings

from dsp_accounts.core import codes_match, hash_code, new_code
from dsp_accounts.django_app import service
from dsp_accounts.django_app.models import EmailCode, EmailLog, User

from .helpers import OWNER_PW, AccountsCase


class CodeRules(SimpleTestCase):
    def test_codes_are_six_digits_and_only_the_right_one_matches(self):
        code = new_code()
        self.assertRegex(code, r"^\d{6}$")
        h = hash_code("secret", "user-1", "verify", code)
        self.assertTrue(codes_match(h, "secret", "user-1", "verify", f" {code} "))
        self.assertFalse(codes_match(h, "secret", "user-2", "verify", code))      # bound to the person
        self.assertFalse(codes_match(h, "secret", "user-1", "reset", code))       # and to the purpose
        self.assertFalse(codes_match(h, "secret", "user-1", "verify", "12345"))


def sent_code() -> str:
    return re.search(r"\b(\d{6})\b", mail.outbox[-1].subject).group(1)


@override_settings(ACCOUNTS_VERIFY_OWNER_EMAIL=True, DEFAULT_FROM_EMAIL="Shop <shop@test.example>")
class OwnerSignUpTests(AccountsCase):
    def setUp(self):
        cache.clear()

    def sign_up(self, email="owner@gmail.test"):
        return self.post("/api/accounts/setup/", {"email": email, "display_name": "Ram", "password": OWNER_PW})

    def test_sign_up_then_code_then_sign_in(self):
        r = self.sign_up()
        self.assertEqual(r.status_code, 201, r.content)
        self.assertTrue(r.json()["verify"] and r.json()["sent"])
        self.assertNotIn("user", r.json())                           # not signed in yet
        self.assertNotIn("dsp_session", r.cookies)
        self.assertTrue(self.get("/api/accounts/session/").json()["needs_setup"])   # still waiting for the code
        login = self.post("/api/accounts/login/", {"email": "owner@gmail.test", "password": OWNER_PW})
        self.assertEqual((login.status_code, login.json()["code"]), (403, "EMAIL_NOT_VERIFIED"))
        wrong = self.post("/api/accounts/verify-email/", {"email": "owner@gmail.test", "code": "000000" if sent_code() != "000000" else "111111"})
        self.assertEqual((wrong.status_code, wrong.json()["code"]), (400, "CODE_WRONG"))
        ok = self.post("/api/accounts/verify-email/", {"email": "owner@gmail.test", "code": sent_code()})
        self.assertEqual(ok.status_code, 200, ok.content)
        self.assertFalse(self.get("/api/accounts/session/").json()["needs_setup"])
        self.assertEqual(self.post("/api/accounts/login/", {"email": "owner@gmail.test", "password": OWNER_PW}).status_code, 200)
        self.assertIn("Welcome", mail.outbox[-1].subject)
        self.assertEqual(self.sign_up("other@gmail.test").json()["code"], "SETUP_DONE")

    def test_the_code_is_only_stored_hashed_and_never_logged(self):
        self.sign_up()
        code = sent_code()
        row = EmailCode.objects.get()
        self.assertNotIn(code, row.code_hash)
        self.assertNotIn(code, EmailLog.objects.get().subject)
        self.assertIn("******", EmailLog.objects.get().subject)

    def test_five_wrong_tries_burn_the_code_and_a_new_one_works(self):
        self.sign_up()
        good = sent_code()
        bad = "123456" if good != "123456" else "654321"
        for _ in range(5):
            self.post("/api/accounts/verify-email/", {"email": "owner@gmail.test", "code": bad})
        burnt = self.post("/api/accounts/verify-email/", {"email": "owner@gmail.test", "code": good})
        self.assertEqual(burnt.json()["code"], "CODE_EXPIRED")
        EmailCode.objects.update(created_at="2000-01-01T00:00:00Z")              # the wait between codes has passed
        self.assertEqual(self.post("/api/accounts/resend/", {"email": "owner@gmail.test"}).status_code, 200)
        self.assertEqual(self.post("/api/accounts/verify-email/", {"email": "owner@gmail.test", "code": sent_code()}).status_code, 200)

    def test_resend_waits_and_a_second_try_replaces_the_unfinished_owner(self):
        self.sign_up()
        self.assertEqual(self.post("/api/accounts/resend/", {"email": "owner@gmail.test"}).json()["code"], "TOO_SOON")
        self.assertEqual(self.post("/api/accounts/resend/", {"email": "nobody@gmail.test"}).json(), {"ok": True, "sent": True})   # nothing revealed
        self.assertEqual(self.sign_up("fixed@gmail.test").status_code, 201)       # mistyped the first email: start again
        self.assertEqual(list(User.objects.values_list("email", flat=True)), ["fixed@gmail.test"])

    def test_a_failed_email_is_recorded_without_breaking_sign_up(self):
        with override_settings(EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend", EMAIL_HOST="127.0.0.1", EMAIL_PORT=1, EMAIL_TIMEOUT=1):
            r = self.sign_up()
        self.assertEqual((r.status_code, r.json()["sent"]), (201, False))
        self.assertFalse(EmailLog.objects.get().ok)

    @override_settings(ACCOUNTS_VERIFY_OWNER_EMAIL=False)
    def test_with_verification_off_the_owner_is_signed_in_at_once(self):
        r = self.sign_up()
        self.assertEqual(r.status_code, 201)
        self.assertIn("dsp_session", r.cookies)


class ForgotPasswordTests(AccountsCase):
    def setUp(self):
        cache.clear()
        self.owner = self.make_owner()
        self.mgr = self.make("manager@shop.test", "manager", password="Old manager pw 1")
        self.cashier = service.create_cashier(self.owner, name="Sam")[0]

    def forgot(self, email):
        return self.post("/api/accounts/forgot/", {"email": email})

    def test_manager_resets_with_the_emailed_code_and_old_sessions_end(self):
        old = self.as_user(self.mgr)
        r = self.forgot("manager@shop.test")
        self.assertEqual(r.json(), {"ok": True, "sent": True})
        self.assertEqual(mail.outbox[-1].to, ["manager@shop.test"])
        User.objects.filter(pk=self.mgr.pk).update(failed_attempts=3)
        wrong = "123456" if sent_code() != "123456" else "654321"
        bad = self.post("/api/accounts/reset/", {"email": "manager@shop.test", "code": wrong, "new_password": "A brand new pw 77"})
        self.assertEqual(bad.json()["code"], "CODE_WRONG")
        weak = self.post("/api/accounts/reset/", {"email": "manager@shop.test", "code": sent_code(), "new_password": "short"})
        self.assertEqual(weak.status_code, 400)
        ok = self.post("/api/accounts/reset/", {"email": "manager@shop.test", "code": sent_code(), "new_password": "A brand new pw 77"})
        self.assertEqual(ok.status_code, 200, ok.content)
        self.assertEqual(old.get("/api/accounts/session/").json()["user"], None)           # signed out everywhere
        self.assertEqual(self.login_client("manager@shop.test", "A brand new pw 77")[1].status_code, 200)
        self.assertEqual(self.login_client("manager@shop.test", "Old manager pw 1")[1].status_code, 401)
        self.assertEqual(self.post("/api/accounts/reset/", {"email": "manager@shop.test", "code": sent_code(), "new_password": "Another pw 9999"}).json()["code"], "CODE_EXPIRED")  # one use

    def test_same_answer_for_unknown_emails_and_cashiers_and_no_mail_goes_out(self):
        before = len(mail.outbox)
        for email in ("nobody@shop.test", self.cashier.email, "nonsense"):
            r = self.forgot(email)
            self.assertEqual((r.status_code, r.json().get("sent")), (200, True), email)
        self.assertEqual(len(mail.outbox), before)

    def test_too_many_requests_from_one_device_are_refused(self):
        for _ in range(15):
            self.forgot("nobody@shop.test")
        self.assertEqual(self.forgot("nobody@shop.test").json()["code"], "RATE_LIMIT")


class CommandTests(AccountsCase):
    def test_test_email_command_sends_and_reports(self):
        from io import StringIO

        from django.core.management import call_command
        out = StringIO()
        call_command("accounts_send_test_email", "me@gmail.test", stdout=out)
        self.assertIn("Sent to me@gmail.test", out.getvalue())
        self.assertEqual(mail.outbox[-1].to, ["me@gmail.test"])
        call_command("accounts_cleanup", stdout=out)
