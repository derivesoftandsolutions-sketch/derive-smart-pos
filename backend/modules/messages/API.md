# API (all need a signed-in person)
- `GET /api/messages/` -> `{conversations: [{id, name, role, unread, last, last_at, last_mine}], unread}`
- `GET /api/messages/unread/` -> `{unread}`
- `GET /api/messages/with/<person id>/` -> `{person, messages: [{id, mine, body, has_image, created_at, read}]}` (marks theirs as read)
- `POST /api/messages/with/<person id>/` multipart `body`, `file` -> 201 `{message}`. Errors: EMPTY, BAD_IMAGE, TOO_BIG, NOT_FOUND
- `GET /api/messages/<message id>/image/?size=thumb` -> picture (WEBP), only for the two people
