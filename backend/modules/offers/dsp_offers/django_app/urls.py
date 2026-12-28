from django.urls import re_path

from . import views

ID = r"[0-9a-fA-F-]{36}"

# mount at api/offers/. Route rules: preview and reading the settings need pos.use; everything else needs offers.manage.
urlpatterns = [
    re_path(r"^$", views.offers),
    re_path(r"^preview/?$", views.preview),
    re_path(r"^settings/?$", views.settings_view),
    re_path(r"^coupons/?$", views.coupons),
    re_path(rf"^coupons/(?P<coupon_id>{ID})/?$", views.coupon_detail),
    re_path(r"^gifts/?$", views.gifts),
    re_path(rf"^gifts/(?P<gift_id>{ID})/?$", views.gift_detail),
    re_path(rf"^gifts/(?P<gift_id>{ID})/image/?$", views.gift_image),
    re_path(rf"^gift-images/(?P<gift_id>{ID})/(?P<variant>file|thumb)/?$", views.gift_image_file),
    re_path(rf"^(?P<offer_id>{ID})/?$", views.offer_detail),
]
