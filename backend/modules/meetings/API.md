# Meetings API (`/api/meetings/`)

Host (permission `meetings.host`, the admin):
| Method and path | What |
|---|---|
| PATCH `host/settings/` | `{enabled}` |
| GET `host/people/` | managers that can be invited |
| GET / POST `host/meetings/` | list (with codes) / create `{title, invitees:[{user_id, label}]}` |
| GET `host/meetings/<id>/` | one meeting |
| POST `host/meetings/<id>/end/` | end it for everyone |
| POST `host/meetings/<id>/invites/` | invite one more person, or give a new code `{user_id, label}` (the old code stops) |
| POST `host/meetings/<id>/invites/<n>/revoke/` | cancel one code and send that person out |

Invited people and the host (permission `meetings.join`):
| Method and path | What |
|---|---|
| GET `settings/` | `{allowed, enabled}` |
| GET `mine/` | my waiting invitations, with my own code |
| POST `join/` | `{code}` -> `{meeting, me, ice_servers}` |
| POST `room/<id>/enter/` | host walks in; a guest who has joined walks back in |
| GET `room/<id>/poll/?signal=&chat=` | who is here, new setup notes for me, new chat lines. `status`: live, ended or removed |
| POST `room/<id>/signal/` | `{to, kind: offer|answer|ice|bye, data}` |
| POST `room/<id>/chat/` | `{text}` |

Errors: `FEATURE_LOCKED`, `MEETINGS_OFF`, `BAD_CODE`, `TOO_MANY_TRIES` (429), `CODE_NEEDED`, `NOT_INVITED`, `ENDED`, `TOO_MANY`, `BAD_PERSON`, `BAD_TITLE`, `NO_ONE`.
