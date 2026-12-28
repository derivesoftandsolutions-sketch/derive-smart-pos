# dsp_meetings

Online meetings between the admin and the shop's managers: video, voice, screen share and written messages.

- Off by default (`enabled` setting); plan feature `meetings`.
- Video and sound go straight between the browsers (WebRTC, everyone to everyone, up to 8 people). The server carries only short setup notes and the written messages. Nothing is recorded.
- The admin makes a meeting and chooses managers. Each gets a **personal join code** (`XXXX-XXXX-XXXX`): signed by the server, bound to that person and that meeting, not stored (it is worked out again when needed). Someone else's code, a cancelled code and a code for an ended meeting are refused; 6 wrong tries lock the person out for 10 minutes.
- The code is delivered through the host's message window (`MEETINGS_NOTIFY`) and is also shown in the manager's own Meetings page.
- A meeting nobody ended closes by itself after 12 hours.
- Strict networks (some mobile data, office firewalls) may need a relay: set `DSP_TURN_URLS`, `DSP_TURN_USER`, `DSP_TURN_PASS` in the host environment (a TURN server such as coturn). Without it, only a public STUN server is used.
- The module never imports another module. The host's `config/meetings_glue.py` supplies the people list and the message.

Tests: `python manage.py test dsp_meetings`.
