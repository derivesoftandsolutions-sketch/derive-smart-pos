from django.test import SimpleTestCase

from dsp_store.core import RuleError, clean_email, clean_gstin, clean_phone, clean_pincode, clean_state, clean_text, clean_upi, gstin_check_char


def make_gstin(body14="27AAPFU0939F1Z"):
    return body14 + gstin_check_char(body14)


class RuleTests(SimpleTestCase):
    def test_known_real_gstin_passes_the_checksum(self):
        self.assertEqual(clean_gstin("27AAPFU0939F1ZV"), "27AAPFU0939F1ZV")
        self.assertEqual(clean_gstin(" 27aapfu0939f1zv "), "27AAPFU0939F1ZV")

    def test_made_gstin_passes_and_a_wrong_digit_fails(self):
        g = make_gstin("29AABCT1332L1Z")
        self.assertEqual(clean_gstin(g), g)
        bad = g[:-1] + ("A" if g[-1] != "A" else "B")
        for value in (bad, "27AAPFU0939F1Z", "99AAPFU0939F1ZV", "XYZ", 5):
            with self.assertRaises(RuleError, msg=value):
                clean_gstin(value)
        self.assertEqual(clean_gstin(""), "")

    def test_pincode_phone_email_upi_state(self):
        self.assertEqual(clean_pincode("411001"), "411001")
        self.assertEqual(clean_phone("+91 98765-43210"), "+919876543210")
        self.assertEqual(clean_email(" Shop@Mail.COM "), "shop@mail.com")
        self.assertEqual(clean_upi("Shop@okbank"), "shop@okbank")
        self.assertEqual(clean_state("27"), "27")
        for fn, bad in ((clean_pincode, "01234"), (clean_pincode, "12345"), (clean_phone, "12ab"), (clean_phone, "123"), (clean_email, "a@b"),
                        (clean_upi, "nobank"), (clean_state, "99"), (clean_state, "5")):
            with self.assertRaises(RuleError, msg=bad):
                fn(bad)

    def test_text_is_tidied_and_limited(self):
        self.assertEqual(clean_text("  a   b ", "x", 10), "a b")
        self.assertEqual(clean_text("a\r\n\n b", "x", 10, multiline=True), "a\n\n b")
        with self.assertRaises(RuleError):
            clean_text("x" * 11, "x", 10)
        with self.assertRaises(RuleError):
            clean_text(5, "x", 10)
