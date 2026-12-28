# Setting up WhatsApp and Telegram (for the shop owner)

You use your **own** accounts. You are responsible for them and for Meta's message charges (billed to your own Meta account).
Do Telegram first: it takes 10 minutes and costs nothing.

## Telegram
1. In Telegram, message **@BotFather** and send `/newbot`. Give a name and a username ending in `bot`.
2. Copy the token (looks like `123456789:AAH...`). Paste it in WhatsApp & Telegram → Connect → Telegram → Save.
3. Open your bot and send the code shown on the screen. The page notices it and sends you a test message: *Setup success*.
4. Customers link themselves: Customers tab → **Link Telegram** → they send the code to your bot. They can send `STOP` any time.

## WhatsApp: you already have a Meta developer app and WhatsApp Business Account
Paste these four values (WhatsApp & Telegram → Connect → WhatsApp):
- **Access token**: Meta Business Settings → Users → System users → add one → *Generate token* with `whatsapp_business_messaging` and
  `whatsapp_business_management`. Use this permanent token, not the 24-hour one.
- **Phone number ID** and **WhatsApp Business Account ID**: Meta app → WhatsApp → API Setup.
- **Your own WhatsApp number**: the test message goes here.

Check before you connect:
- A number used in the WhatsApp **Business phone app** must be registered for the Cloud API to send from it. Doing so can stop the phone
  app on that number (unless you use Meta's coexistence mode). If unsure, use a new number for messaging.
- If another provider (Gupshup, Twilio, Interakt…) manages your account, one account cannot be used by two senders. Keep that provider,
  or use your own Meta app here.
- A Meta app has one webhook address. This version only **sends**, so it does not touch your existing webhook.

## WhatsApp: you have no Meta account yet
Create it yourself (developers.facebook.com → My Apps → Create App → Business → add WhatsApp; Meta gives a free test number), or press
**Help → Set it up for me (paid)** and we do it with you.

## Templates (needed to message people who have not written to you in the last 24 hours)
In WhatsApp Manager → Message templates, create one with a single variable in the body, for example `Message from our shop: {{1}}`.
Category **Utility** for bills, **Marketing** for offers. Type the exact names and language in the form. Offers need the customer's agreement.

## If something goes wrong
The screen shows Meta's message in plain words (expired token, number not allowed, template missing…). Still stuck: Help → *I have a
problem*. We see the recent errors you agree to send, never your token or your messages.
