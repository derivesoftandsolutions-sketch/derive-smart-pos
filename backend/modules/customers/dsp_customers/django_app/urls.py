from django.urls import re_path

from . import views

ID = r"[0-9a-fA-F-]{36}"

# mount at api/customers/. The host's route rules decide who may call: reading, adding and taking payments need customers.use;
# changing a customer or correcting an account (adjust) needs customers.manage.
urlpatterns = [
    re_path(r"^$", views.customers),
    re_path(rf"^payment/(?P<customer_id>{ID})/?$", views.payment),
    re_path(rf"^adjust/(?P<customer_id>{ID})/?$", views.adjust),
    re_path(rf"^(?P<customer_id>{ID})/?$", views.customer_detail),
]
