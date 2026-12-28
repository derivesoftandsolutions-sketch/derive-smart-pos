import json

from django.test import SimpleTestCase

from dsp_accounts.core import clean_domain, domain_from_company, first_name_of, login_id
from dsp_accounts.django_app.models import User

from .helpers import AccountsCase


class LoginIdRules(SimpleTestCase):
    def test_login_id_and_domain(self):
        self.assertEqual(login_id("Sam Kumar", 1, "rs.com"), "sam0001@rs.com")
        self.assertEqual(login_id("  ÉLAN ", 12, "rs.com"), "lan0012@rs.com")
        self.assertEqual(login_id("रवि", 3, "rs.com"), "cashier0003@rs.com")
        self.assertEqual(first_name_of("O'Neil"), "oneil")
        self.assertEqual(domain_from_company("ROOT & SEED PRODUCTS"), "rs.com")
        self.assertEqual(domain_from_company(""), "shop.com")
        self.assertEqual([clean_domain(x) for x in ("RS", "@rs.com", "rs .com", " ", "a_b")], ["rs.com", "rs.com", "rs.com", "", "ab.com"])


class CashierTests(AccountsCase):
    def setUp(self):
        self.owner = self.make_owner()
        self.admin = self.as_user(self.owner)

    def make(self, name="Sam", **extra):
        return self.admin.post("/api/accounts/cashiers/", data=json.dumps({"name": name, **extra}), content_type="application/json", HTTP_X_DSP_CLIENT="t")

    def test_ids_count_up_and_are_never_reused(self):
        self.assertEqual(self.admin.get("/api/accounts/cashiers/?name=Sam").json(), {"domain": "rs.com", "number": 1, "login_id": "sam0001@rs.com"})
        a = self.make("Sam Kumar")
        self.assertEqual(a.status_code, 201, a.content)
        self.assertEqual((a.json()["user"]["email"], a.json()["user"]["cashier_no"], a.json()["user"]["display_name"]), ("sam0001@rs.com", 1, "Sam Kumar"))
        b = self.make("Ravi")
        self.assertEqual(b.json()["user"]["email"], "ravi0002@rs.com")
        self.admin.patch(f"/api/accounts/users/{a.json()['user']['id']}/", data=json.dumps({"is_active": False}), content_type="application/json", HTTP_X_DSP_CLIENT="t")
        self.assertEqual(self.make("Sam").json()["user"]["email"], "sam0003@rs.com")  # 0001 stays taken

    def test_the_one_time_password_signs_in_and_must_be_changed(self):
        made = self.make("Sam").json()
        r = self.client.post("/api/accounts/login/", data=json.dumps({"email": "sam0001@rs.com", "password": made["password"]}), content_type="application/json", HTTP_X_DSP_CLIENT="t")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertTrue(r.json()["user"]["must_change_password"])
        self.assertEqual(User.objects.get(email="sam0001@rs.com").role, "cashier")

    def test_reset_gives_a_new_password_and_only_admins_may_do_it(self):
        made = self.make("Sam").json()
        uid = made["user"]["id"]
        r = self.admin.post(f"/api/accounts/users/{uid}/reset/", data=json.dumps({"generate": True}), content_type="application/json", HTTP_X_DSP_CLIENT="t")
        self.assertEqual(r.status_code, 200)
        self.assertNotEqual(r.json()["password"], made["password"])
        cashier = self.as_user(User.objects.get(pk=uid))
        self.assertEqual(cashier.post("/api/accounts/cashiers/", data=json.dumps({"name": "X"}), content_type="application/json", HTTP_X_DSP_CLIENT="t").status_code, 403)
        self.assertEqual(self.make("   ").status_code, 400)
