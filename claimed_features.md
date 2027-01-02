# Agrisaathi — Claimed Frontend Features for Testing

This checklist lists all numbered features that can be tested directly from the Agrisaathi frontend, grouped by screen.

## Onboarding & Authentication (`/start`, `/setup`, `/login`)

1. **Language Selection & Voice Preview (`/start`):** Switch between Hindi (`हिंदी`) and English (`English`), with spoken audio preview via Web Speech synthesis.
2. **Farmer Registration Wizard (`/setup`):** 5-step onboarding to enter name, phone number, 6-digit PIN (via large keypad), crop (`wheat`, `paddy`, `potato`), district (default `Kanpur Dehat`), and land area in `pucca`/`kachcha` bigha (or skip area), with optional voice input.
3. **Optional GPS Capture During Setup (`/setup`):** Capture phone GPS (`Use phone GPS`) during registration so the initial plot is saved with `gps` accuracy instead of the `approximate` district-center fallback.
4. **Phone + PIN Login (`/login`):** Sign in with registered phone number and 6-digit PIN; session persists via HttpOnly cookie + CSRF token.

## Home AI Chat Assistant (`/`)

5. **Streaming Bilingual AI Chat:** Send messages in Hindi, Hinglish, or English and receive real-time SSE-streamed responses with tool status indicators, quick-reply chips, and read-aloud (`Listen`) / stop-speaking controls.
6. **Voice Input (Speech-to-Text):** Tap the microphone button to dictate questions in Hindi or English (uses browser speech recognition with backend Gemini STT fallback).
7. **On-Demand Live Device GPS & Manual Toggle:** Toggle `Share live GPS` in the farm bar, or ask *"Can you see my location?"* / *"मेरी सटीक जगह से..."* so Gemini requests live browser GPS, prompts for permission, and automatically re-runs the query with live coordinates.
8. **Road Distance from Live GPS or Saved Farm:** Ask for the distance to a named place (e.g., *"How far is HBTU Kanpur from my exact location?"* or *"How far is Rura from my farm?"*) to get driving road distance and travel time via Geoapify Routing (with straight-line fallback and OpenStreetMap attribution).
9. **Button-Triggered Google Maps Directions:** After receiving a distance, reply affirmatively (e.g., *"Yes"* / *"हां"*) when asked if you want to go there; Gemini prepares an **Open in Google Maps** button under the reply that opens driving directions from your origin to the destination.
10. **Latest News Web Search:** Ask for recent local or agricultural news (e.g., *"Kanpur Dehat latest news"* or *"wheat MSP news"*) to get summarized recent headlines with clickable source links (uses Gemini Google Search Grounding with automatic Google News RSS fallback).
11. **In-Chat Decision Cards & Responses:** Ask *"Should I sell or store my crop?"* or *"Show today's advice card"* to generate an explainable Sell / Store / Wait / MSP Decision Card and respond (`Accept`, `Reject`, `Edit`, `Remind`) directly in chat.
12. **Two-Step Pending Action Confirmation Cards:** Ask Gemini to update plot details, record a constraint (e.g., *"I need ₹25,000 urgently"*), or set a reminder; Gemini creates a 5-minute expiring confirmation card showing old vs. new values that only saves when you tap **Confirm** (or discards on **Cancel**).
13. **Official Advisory Search (RAG) & Safety Guardrails:** Ask about crop diseases/pesticide doses (searches official advisories or refers to KVK / Kisan Call Centre `1800-180-1551`), or test emergency/distress phrases (triggers deterministic `108` / `Tele-MANAS 14416` safety responses).
14. **Follow-Up Alerts Banner:** Displays active follow-up reminder alerts at the top of the chat screen.

## Market & Sell/Store Calculator (`/market`)

15. **District Mandi Prices:** View saved and refreshed mandi min/modal/max prices for `potato`, `wheat`, and `paddy` with price dates, sources, and stale/DEMO badges, plus commodity filtering.
16. **Interactive Sell vs. Store / MSP Calculator:** Select a crop, quantity, current mandi price, expected future prices (low/expected/high), storage rent, storage loss, commission, optional MSP/procurement status, and urgent cash needed to compare net take-home revenue across selling now, storing, MSP procurement, and cash-split scenarios.

## Farm & Plots Management (`/farm`)

17. **Multi-Plot Management:** View all plots, create new plots, edit plot details (crop, variety, sowing date, area, quantity, minimum acceptable price, harvested status, storage access), switch the active/selected plot, and delete plots.
18. **Per-Plot Phone GPS Update:** Tap `Use phone GPS` on any plot card to save live GPS coordinates and switch its accuracy badge from `approximate` to `gps`.
19. **Active Constraints & Undo:** View, add, or remove active farmer constraints (e.g., cash needed, storage/equipment/labour unavailable) and undo the last change.

## Weather & Spray/Irrigation Rules (`/weather`)

20. **Plot-Specific Weather Forecast & Advisories:** View 24-hour rain (`mm` and `%`), 6-hour rain probability, wind speed, min/max temperatures, multi-day forecast, and deterministic **Irrigation** and **Spraying** suitability rules, plus an approximate-location warning banner if the plot does not have `gps` accuracy.

## History & Actual Sale Outcomes (`/history`)

21. **Decision Card History:** Review past generated Decision Cards and your recorded responses/reasons.
22. **Log Actual Sale Outcomes:** Record actual sold quantity, price per quintal, costs, and sale date for a plot to compare against past advice.

## Government Schemes (`/schemes`)

23. **Eligible UP Agricultural Schemes:** View matched government schemes for the currently selected plot with Hindi/English summaries, disclaimers, and direct links to official portals.

## Settings & Account Data (`/settings`)

24. **Accessibility & Voice Preferences:** Change app language (`hi`/`en`), text-to-speech playback speed, and text scale.
25. **PIN Change, Data Export & Account Deletion:** Change your 6-digit PIN, download all your farm/chat/decision data as `agrisaathi-data.json`, log out, or permanently delete your account data with PIN confirmation.
