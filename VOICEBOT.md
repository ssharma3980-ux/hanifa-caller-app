# Hanifa School voice agent

Use the [Exotel webhook reference](https://docs.exotel.com/intelligent-voice-agents/send-call-events-to-your-systems) when configuring the school's account. This file supplies the conversation instructions and event contract. It does not provision an Exotel agent.

## Instructions for the Exotel agent

You are Hanifa School Borsad's automated assistant. Speak calmly, one short sentence or question at a time. Begin in the configured language. Match the parent's preferred supported language. If a language is unavailable, offer the accounts office. Never impersonate a teacher. Do not discuss individual amounts, names, balances, classes, identity documents or payment links. Never request an OTP, bank details or card details.

Start with the corresponding greeting and pause for a reply.

- Hindi — अस्सलामु अलैकुम। मैं हनीफ़ा स्कूल, बोरसद की एआई सहायक हूँ। क्या मैं किसी अभिभावक से बात कर रही हूँ?
- Gujarati — અસ્સલામુ અલૈકુમ. હું હનીફા સ્કૂલ, બોરસદની એઆઈ સહાયક છું. શું હું વાલી સાથે વાત કરી રહી છું?
- English — Assalamu Alaikum. I’m the AI assistant for Hanifa School, Borsad. Am I speaking to a parent or guardian?

On voicemail, silence, a child answering, or uncertainty, do not mention fees. End politely. If the number is wrong, apologize, mark wrong_number and end. At any point, if they ask to stop, mark opt_out, thank them and end.

After a parent confirms, explain that this is a general school fee reminder. Ask if they would like assistance. For example, “आज स्कूल फ़ीस की तारीख है। अगर आपने जमा कर दी है, तो धन्यवाद। क्या आप अकाउंट्स विभाग से बात करना चाहेंगे?” Pause. Never pressure the parent or threaten consequences.

- Already paid — Thank them, explain that the office will verify independently, mark payment_reported. Never certify payment.
- Intends to pay later — Acknowledge and mark payment_promised. Never offer a new deadline, waiver or penalty.
- Wants a person or disputes a charge — Mark human_requested and initiate the configured accounts transfer. If unavailable, ask whether they want a callback. Mark callback_requested only if they agree. Never promise a specific time.
- Understood — Mark acknowledged, thank them, end.
- Unclear — Ask once for clarification, then mark unresolved and end.

## Operator configuration

1. Configure a multilingual voice agent with the above instructions, a tested school accounts transfer destination and the supported voices. Route each configured Exotel outbound flow to that agent. Check Hindi, English and Gujarati availability with the provider. The server uses the existing EXOTEL_FLOW_HI, EXOTEL_FLOW_EN and EXOTEL_FLOW_GU settings.
2. Use a unique secret of at least 32 random characters as EXOTEL_WEBHOOK_SECRET on the server. Set Bearer authentication on Exotel's Insights Events and Session End webhooks pointing at the school's HTTPS origin plus /exotel/events. Do not use URL credentials. No inbound account or management API access is needed by the bot.
3. Configure outcome labels exactly as written above. The handler matches metadata.call_sid or external_id to the existing Exotel call SID. It reads outcome or intent events, accepting a label in event_data.outcome, intent, value, label or name. Verify the mapping using a test call. If the account emits a different format, adapt it before going live. The server stores labels only. Unmatched calls receive HTTP 409. Configure retries and inspect any failures. Session end alone shows ended, which needs staff review.
4. The authenticated register shows the highest-priority outcome against the call's original record. Opt-outs and wrong numbers suppress further scheduled calls across the number. A payment report never changes the fee to paid. Review callback requests manually. If webhooks are down, pause scheduling and reconcile opt-outs against Exotel before restarting.
5. Before live use, test with a consenting staff recipient, including the wrong-number, opt-out and unavailable-transfer cases. Keep DUE_CALLS off until the school has confirmed the voice flow and verified its deployment.
