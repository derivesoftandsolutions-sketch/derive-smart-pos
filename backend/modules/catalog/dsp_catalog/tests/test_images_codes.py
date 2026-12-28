import io
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from PIL import Image

from dsp_audit.django_app.models import AuditEntry
from dsp_catalog.django_app.models import ProductImage
from .test_api import CatalogCase


def png(size=(300, 200), fmt="PNG"):
    buf = io.BytesIO()
    Image.new("RGB", size, (200, 30, 30)).save(buf, fmt)
    return SimpleUploadedFile("a." + fmt.lower(), buf.getvalue(), content_type="image/" + fmt.lower())


class ItemCodeTests(CatalogCase):
    def test_codes_follow_the_prefix_and_digits_from_settings(self):
        self.assertEqual(self.product(name="A")["code"], "ITM0001")
        self.call("patch", "settings/", {"item_code_prefix": "rs", "item_code_digits": 4})
        self.assertEqual(self.call("get", "settings/").json()["settings"]["next_item_code"], "RS0002")
        self.assertEqual(self.product(name="B")["code"], "RS0002")
        self.assertEqual(self.product(name="C")["code"], "RS0003")

    def test_typed_code_is_kept_and_auto_off_leaves_it_empty(self):
        self.assertEqual(self.product(name="A", code="MY1")["code"], "MY1")
        self.call("patch", "settings/", {"item_code_auto": False})
        self.assertEqual(self.product(name="B")["code"], "")

    def test_taken_codes_are_skipped_and_bad_settings_refused(self):
        self.call("patch", "settings/", {"item_code_prefix": "RS"})
        self.product(name="A", code="RS0001")
        self.assertEqual(self.product(name="B")["code"], "RS0002")
        for bad in ({"item_code_prefix": "toolong1"}, {"item_code_digits": 0}, {"item_code_digits": 9}, {"item_code_auto": "yes"}, {"item_code_prefix": 5}):
            self.assertEqual(self.call("patch", "settings/", bad).status_code, 400, bad)


@override_settings(CATALOG_MEDIA_ROOT=tempfile.mkdtemp())
class ImageTests(CatalogCase):
    def up(self, pid, f):
        return self.client.post(f"/api/catalog/products/{pid}/images/", {"file": f})

    def test_first_is_primary_three_max_and_files_are_served(self):
        p = self.product()
        r = self.up(p["id"], png((2000, 1000)))
        self.assertEqual(r.status_code, 201, r.content)
        imgs = r.json()["product"]["images"]
        self.assertEqual((len(imgs), imgs[0]["is_primary"]), (1, True))
        self.assertEqual(r.json()["product"]["image_url"], imgs[0]["thumb_url"])
        full = self.client.get(imgs[0]["url"].replace("/api/catalog/", "/api/catalog/"))
        self.assertEqual((full.status_code, full["Content-Type"]), (200, "image/webp"))
        self.assertEqual(Image.open(io.BytesIO(b"".join(full.streaming_content))).width, 1200)
        self.assertEqual(self.client.get(imgs[0]["thumb_url"]).status_code, 200)
        self.up(p["id"], png()); self.up(p["id"], png("".join([]) or (50, 50), "JPEG"))
        self.assertEqual(self.up(p["id"], png()).status_code, 409)
        self.assertEqual(self.call("get", f"products/{p['id']}/").json()["product"]["images"][0]["is_primary"], True)

    def test_make_primary_then_remove_promotes_another(self):
        p = self.product()
        self.up(p["id"], png()); r = self.up(p["id"], png())
        a, b = [i["id"] for i in r.json()["product"]["images"]]
        r = self.call("patch", f"images/{b}/", {"primary": True}).json()["product"]
        self.assertEqual([i["id"] for i in r["images"]], [b, a])
        r = self.call("delete", f"images/{b}/").json()["product"]
        self.assertEqual([(i["id"], i["is_primary"]) for i in r["images"]], [(a, True)])
        self.assertEqual(ProductImage.objects.count(), 1)
        self.assertEqual(self.client.get(f"/api/catalog/images/{b}/file/").status_code, 404)

    def test_bad_files_refused(self):
        p = self.product()
        self.assertEqual(self.up(p["id"], SimpleUploadedFile("x.png", b"not a picture")).json()["code"], "BAD_IMAGE")
        gif = io.BytesIO(); Image.new("RGB", (5, 5)).save(gif, "GIF")
        self.assertEqual(self.up(p["id"], SimpleUploadedFile("x.gif", gif.getvalue())).json()["code"], "BAD_IMAGE")
        self.assertEqual(self.up(p["id"], SimpleUploadedFile("big.png", b"0" * (5 * 1024 * 1024 + 1))).json()["code"], "TOO_BIG")
        self.assertEqual(self.client.post(f"/api/catalog/products/{p['id']}/images/").json()["code"], "NO_FILE")
        self.assertEqual(self.call("patch", f"images/{ProductImage.objects.model._meta.pk.default()}/", {"primary": True}).status_code, 404)

    def test_audited(self):
        p = self.product(); r = self.up(p["id"], png())
        self.call("delete", f"images/{r.json()['product']['images'][0]['id']}/")
        acts = self.actions()
        self.assertIn("product.image_added", acts); self.assertIn("product.image_removed", acts)


def shop_rs():
    return "RS"


class SharedPrefixTests(CatalogCase):
    @override_settings(CATALOG_SHARED_PREFIX="dsp_catalog.tests.test_images_codes.shop_rs")
    def test_the_shop_code_starts_every_item_code_and_cannot_be_overridden_here(self):
        s = self.call("get", "settings/").json()["settings"]
        self.assertEqual((s["item_code_prefix"], s["item_code_prefix_shared"], s["next_item_code"]), ("RS", True, "RS0001"))
        self.assertEqual(self.product(name="A")["code"], "RS0001")
        self.assertEqual(self.call("patch", "settings/", {"item_code_prefix": "ZZ"}).json()["code"], "BAD_SETTING")
        self.assertEqual(self.call("patch", "settings/", {"item_code_prefix": "rs", "item_code_digits": 3}).status_code, 200)  # same as the shop code: fine
        self.assertEqual(self.product(name="B")["code"], "RS002")

    def test_without_a_shop_code_the_own_prefix_is_used(self):
        self.assertEqual(self.call("get", "settings/").json()["settings"]["item_code_prefix_shared"], False)
        self.assertEqual(self.product(name="A")["code"], "ITM0001")
