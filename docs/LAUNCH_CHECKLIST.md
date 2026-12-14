# Launch checklist

What has to be true before Lumi is opened to the public and shared on LinkedIn. Tick a box in the same pull request that does the work.

**Status (2026-12-10):** voice is back on. The other project that shared Lumi's free tiers is switched off for now, so Lumi has the quota to itself, but it still has no accounts of its own (section 1).

**No secrets in this file.** No keys, passwords, account emails or private dashboard links. Secrets live only in Vercel, GitHub Actions and LiveKit Cloud (see [SETUP.md](SETUP.md)); this file names *which* secret, never its value.

The work comes in three phases. Each section below says which phase it belongs to.

| Phase | Goal | Cost |
| --- | --- | --- |
| 1. Own quota | Lumi gets its own accounts and limits, and voice comes back on | $0 |
| 2. Public beta | Safe for strangers: abuse limits, privacy, monitoring, domain. Ends with the LinkedIn post | about $12 a year (the domain) |
| 3. Real users | Only if people keep coming back: paid plans, accounts | from $50 a month |

Costs are list prices; the sources and the per-conversation estimate are in [TECH_STACK.md](TECH_STACK.md) §15 and on `/stats`.

## Decisions first

These change what gets built, so answer them before starting. Record each answer in the decision log in [PROJECT_PLAN.md](PROJECT_PLAN.md).

- [ ] **Goal:** a portfolio piece that keeps working (stop after Phase 2), or a product with returning users (Phase 3)?
- [ ] **New services:** are Cloudflare Turnstile (bot check), an uptime monitor and an error tracker OK? All are free, but CLAUDE.md says to ask before adding any service.
- [ ] **Daily cap storage:** count sessions in Postgres through the agent (no new service, keeps the agent as the only database writer), or in a key-value store (a new service)?
- [ ] **Launch month:** pay for LiveKit Ship ($50 a month: 20 sessions at once, no cold start) for the month of the post, or stay on the free plan?
- [ ] **Domain name** to buy.

## 1. Accounts and quotas (Phase 1)

Free plans are per project, so separate accounts give Lumi its own quota at $0.

- [ ] Create a LiveKit Cloud project for Lumi only and deploy the agent there.
- [ ] Give Lumi its own Groq, Gemini, Deepgram, Tavily and ElevenLabs keys.
- [ ] Use separate keys for production, local development and CI. On 2026-11-12 testing used up the day's Groq quota that the live site needed.
- [ ] Update the Vercel, GitHub Actions and LiveKit agent secrets to the new keys.
- [ ] Remove the old shared keys from every Lumi environment.

## 2. Secrets and the repo (Phase 1)

- [x] The repo is public.
- [x] `.env` and `.env.*` are git-ignored; only `.env.example` (no values) is committed.
- [ ] Turn on GitHub secret scanning and push protection (free for public repos).
- [ ] Scan the whole git history for keys once. Rotate any key ever committed, even if it was later deleted.
- [ ] Turn on Dependabot alerts.
- [ ] Protect `main`: changes arrive through pull requests with CI green.
- [ ] Vercel: Preview deployments use their own keys, not production's.
- [ ] The `/stats` password is long and random, and is never pasted anywhere public.

## 3. Rate limiting and abuse (Phase 2)

`/api/token` is public on purpose (no login), so anyone can call it in a loop and start sessions. Each session uses LiveKit minutes, speech credit and model tokens.

Already in place:

- [x] Tokens expire after 15 minutes, and the server picks the room and agent, not the caller.
- [x] The agent ends a session after 3 minutes of silence or 10 minutes in total (`agent/config.py`).
- [x] Web search text can't delete tasks or facts (`tools.refuse_after_search`).
- [x] Facts are capped at 20 per user, so prompts can't grow without limit.
- [x] Kill switch: `NEXT_PUBLIC_VOICE_PAUSED=1` and a redeploy turns voice off everywhere, page and token route.

To do:

- [ ] **Bot check** before a token is issued (Cloudflare Turnstile, if approved above).
- [ ] **Busy limit:** the token route counts active `lumi_` rooms (`RoomServiceClient`, already used by `/stats`) and refuses at the plan's limit (5 on free). The page then says "Lumi is busy, try again in a few minutes".
- [ ] **Per-visitor daily limit:** a few sessions a day per browser id and per IP.
- [ ] **Global daily cap:** stop issuing tokens after N sessions a day. The page says "Lumi is resting, back tomorrow".
- [ ] **Origin check:** the token route only answers requests from Lumi's own domains.
- [ ] Consider shorter sessions for the public: 1 minute of silence and 5 minutes in total. That saves about $0.02 a minute once past the free minutes.
- [ ] Set a spending limit and a billing alert on every account that has a card.

## 4. Identity and authentication (Phase 2)

There is no login: each browser gets a random anonymous id (a UUID in localStorage), and the agent uses it to find that browser's tasks and facts. The id works like a password. Anyone who has it can open that board.

- [ ] Check the id is never shown on the page, put in a URL, written to logs, or shown on `/stats`.
- [ ] The privacy page says the board lives in this browser only: clearing site data or switching devices starts a new, empty board.
- [ ] A "start fresh" action that deletes the board and makes a new id.
- [ ] Decide: stay anonymous for the beta (no friction, no new service), and add accounts in Phase 3 only if people ask for their board on more than one device. Accounts need an auth provider, which is a new service.

## 5. Privacy and data (Phase 2)

- [ ] A privacy page that says, in plain words, what goes where: voice to Deepgram (speech to text and back), text to Groq and, as a fallback, Google Gemini, and tasks and facts to Neon Postgres. Searches go to Tavily. Lumi's replies (text) go to ElevenLabs to be spoken.
- [ ] A consent line before the mic turns on, linking to the privacy page.
- [ ] "Delete everything": removes this browser's tasks and facts for good, done through the agent (the database's only writer).
- [ ] Soft-deleted tasks are purged after a set number of days, and the privacy page says how long.
- [ ] Gemini's free tier may use prompts to improve Google's products. Pay for Gemini, or drop it as the fallback, before real users.
- [ ] Tell users not to say sensitive personal information to Lumi.
- [ ] No analytics or tracking cookies (localStorage only holds the id and a cached board). Recheck if analytics are ever added.

## 6. The first visit (Phase 1)

A visitor who sees "couldn't wake up" won't come back or leave feedback.

- [ ] Connect when the lantern is tapped, not on page load. Today the page starts an agent on every visit, even when nobody talks.
- [ ] Show "waking up" during the free plan's cold start (10 to 20 s).
- [ ] Clear messages for each failure: mic blocked, no mic, busy, daily cap, quota used up.
- [ ] Without a mic, the page offers the demo video.
- [x] Turn voice back on (2026-12-10): delete `NEXT_PUBLIC_VOICE_PAUSED` in Vercel, redeploy, remove the "paused" note in README.md, and add a decision-log line.

## 7. Monitoring (Phase 2)

- [ ] An uptime monitor on the page and on `/api/token`, alerting by email.
- [ ] An error tracker for the page and the agent, or a daily look at the Vercel and LiveKit logs if no new service is approved.
- [ ] A daily check of `/stats` during launch week, plus a quota alert when any free plan passes 80%.
- [ ] LiveKit usage and billing alerts set in its dashboard.

## 8. Quality gates (before the post)

- [ ] CI is green on `main`.
- [ ] A full eval run passes, done at least 24 hours before the post (it uses about half a day's Groq quota).
- [ ] The voice smoke check passes on the live URL ([SMOKE_TEST.md](SMOKE_TEST.md)): desktop Chrome, desktop Safari, an iPhone and an Android phone.
- [ ] Load check: open 6 sessions at once. The 6th sees "busy", not an error.
- [ ] Keyboard and screen reader check: every button has a label, and the lantern works with Enter and Space.
- [ ] [CODE_MAP.md](CODE_MAP.md), [TECH_STACK.md](TECH_STACK.md) and [PROJECT_PLAN.md](PROJECT_PLAN.md) are updated for every change above.
- [ ] CLAUDE.md's "$0 budget" and "no new services" rules are updated if a paid plan or a new service was approved.

## 9. Domain (Phase 2)

- [ ] Pick a name. A `.com` is about $12 a year; `.app`, `.dev`, `.io` and `.ai` cost more.
- [ ] Check the renewal price, not only the first year's (some names are "premium" and renew high).
- [ ] Buy from a registrar with free WHOIS privacy, turn on auto-renew, and turn on two-factor login.
- [ ] Add the domain in Vercel and set the DNS records it shows. HTTPS is automatic.
- [ ] Redirect `www` to the bare domain (or the other way round), so there is one address.
- [ ] The old `vercel.app` link keeps working, because it is already on a CV.
- [ ] Add the new domain to the origin check and the bot check's allowed hostnames.
- [ ] Update the README, the repo's website field, the CV and the LinkedIn profile.
- [ ] Paste the link into LinkedIn's Post Inspector and check the preview image and title.

## 10. LinkedIn post (end of Phase 2)

Post only when sections 1 to 9 are done and voice is back on. A post brings most of its visitors in the first day or two, and many arrive in the same hour. If 1,000 people see it and 5% try Lumi, that's 50 conversations in a day, a quarter of the free plan's monthly minutes, and more than 5 at once.

Before:

- [ ] Record a 30 to 60 s screen recording of a real conversation, with captions (many people scroll with the sound off).
- [ ] Record the 3 to 5 minute demo video (also the backup when the live site has a cold start or a quota problem).
- [ ] Set up a feedback channel: a GitHub issue template, or a free form linked from the page.
- [ ] Decide the launch-month LiveKit plan (see "Decisions first").
- [ ] No full eval or benchmark runs in the 24 hours before.

The post:

- [ ] Lead with the recording, so people see it work without a mic.
- [ ] Say what's different: the board changes before Lumi finishes speaking, and every change is read back from the database.
- [ ] Ask for specific feedback: "Try 3 commands. Tell me where it misheard you or felt slow."
- [ ] Link the live site and the GitHub repo.
- [ ] Post on a weekday morning in your audience's time zone, and stay 2 to 3 hours to reply.

After:

- [ ] Watch `/stats` and the alerts for the first 48 hours; the kill switch is the fallback.
- [ ] Turn feedback into GitHub issues and reply to each person.
- [ ] Follow up 2 to 3 weeks later with real numbers from `/stats`: how many people tried it, median reply time, what broke and what you fixed.

## 11. Later (Phase 3, only if people come back)

- [ ] LiveKit Ship: 5,000 minutes a month, 20 sessions at once, no cold start.
- [ ] Paid Groq, Gemini and Deepgram: no daily caps, and no training on prompts.
- [ ] ElevenLabs: its free plan is non-commercial and needs a credit on the page (already shown). A paid plan for commercial use, or Aura only.
- [ ] Vercel Pro if Lumi becomes commercial (Hobby is for non-commercial use only).
- [ ] Accounts, if people want their board on more than one device.
