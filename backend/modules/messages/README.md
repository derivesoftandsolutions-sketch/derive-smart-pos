# dsp_messages

Chat between the people of one shop: text, one picture per message, unread counts. Messages keep people by id only.

Install: add `dsp_messages.django_app` to INSTALLED_APPS, mount `path("api/messages/", include("dsp_messages.django_app.urls"))`, add the route rule `("/api/messages", "*", "@authenticated")`, and set `MESSAGES_PEOPLE` to a function `fn(user) -> [{"id","name","role"}]` saying who that person may write to (the demo host: every other active person except the developer account).

Depends on `dsp_catalog` only for picture checking and the media folder (`images.process`, `media_root`). Pictures are private to the two people in the chat.
