from django.urls import re_path

from . import views

ID = r"[0-9a-fA-F-]{36}"

# mount at api/catalog/. The host's route rules decide who may call (README): reads need catalog.view, writes catalog.edit.
urlpatterns = [
    re_path(r"^settings/?$", views.settings_view),
    re_path(r"^categories/?$", views.categories),
    re_path(rf"^categories/(?P<category_id>{ID})/?$", views.category_detail),
    re_path(r"^products/?$", views.products),
    re_path(rf"^products/(?P<product_id>{ID})/?$", views.product_detail),
    re_path(rf"^products/(?P<product_id>{ID})/stock/?$", views.product_stock),
    re_path(rf"^products/(?P<product_id>{ID})/movements/?$", views.product_movements),
    re_path(rf"^products/(?P<product_id>{ID})/barcode/?$", views.product_barcode),
    re_path(rf"^products/(?P<product_id>{ID})/images/?$", views.product_images),
    re_path(rf"^images/(?P<image_id>{ID})/(?P<variant>file|thumb)/?$", views.image_file),
    re_path(rf"^images/(?P<image_id>{ID})/?$", views.image_detail),
]
