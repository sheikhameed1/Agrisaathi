import type { Language } from "../types/api";

const STRINGS = {
  hi: {
    appName: "कृषिसाथी",
    tagline: "आप असल में कितना घर ले जाएंगे — समझिए और सही फैसला लीजिए",
    chooseLang: "अपनी भाषा चुनें",
    loginBtn: "लॉग इन करें",
    setupBtn: "खाता बनाएं और खेत जोड़ें",
    menu: "मेनू",
    help: "मदद",
    back: "वापस",
    home: "होम",
    marketTile: "मंडी भाव",
    farmTile: "मेरा खेत",
    weatherTile: "मौसम",
    historyTile: "इतिहास",
    schemesTile: "योजनाएं",
    settings: "प्रोफ़ाइल और सेटिंग",
    readAloud: "सुनें",
    stopRead: "रोकें",
    phoneLabel: "मोबाइल नंबर",
    pinLabel: "6 अंकों का PIN (बोला नहीं जाएगा)",
    askPlaceholder: "अपना सवाल लिखें या माइक दबाकर बोलें...",
    send: "भेजें",
    tapToSpeak: "बोलने के लिए माइक दबाएं",
    listening: "सुन रहे हैं... फिर दबाकर रोकें",
    confirm: "हाँ, सहेजें",
    cancel: "रद्द करें",
    accept: "मानें",
    reject: "अस्वीकार / कारण बताएं",
    remind: "बाद में याद दिलाएं",
    refresh: "ताज़ा करें",
    staleBadge: "पुराना डेटा",
    demoBadge: "DEMO डेटा",
    loading: "लोड हो रहा है...",
    retry: "फिर कोशिश करें",
    noPlot: "अभी कोई खेत नहीं जुड़ा है।",
    potato: "आलू",
    wheat: "गेहूँ",
    paddy: "धान",
    logout: "लॉग आउट",
  },
  en: {
    appName: "Agrisaathi",
    tagline: "Works out what you'll actually take home, remembers why you said no, and adapts",
    chooseLang: "Choose your language",
    loginBtn: "Log in",
    setupBtn: "Create account & add farm",
    menu: "Menu",
    help: "Help",
    back: "Back",
    home: "Home",
    marketTile: "Markets",
    farmTile: "My Farm",
    weatherTile: "Weather",
    historyTile: "History",
    schemesTile: "Schemes",
    settings: "Profile & Settings",
    readAloud: "Read aloud",
    stopRead: "Stop",
    phoneLabel: "Mobile number",
    pinLabel: "6-digit PIN (never spoken)",
    askPlaceholder: "Type your question or tap the mic...",
    send: "Send",
    tapToSpeak: "Tap the mic to speak",
    listening: "Listening... tap again to stop",
    confirm: "Yes, save",
    cancel: "Cancel",
    accept: "Accept",
    reject: "Reject / Give reason",
    remind: "Remind later",
    refresh: "Refresh",
    staleBadge: "Stale data",
    demoBadge: "DEMO DATA",
    loading: "Loading...",
    retry: "Try again",
    noPlot: "No plot added yet.",
    potato: "Potato",
    wheat: "Wheat",
    paddy: "Paddy",
    logout: "Log out",
  },
} as const;

export type StringKey = keyof typeof STRINGS.hi;

export function t(lang: Language, key: StringKey): string {
  return STRINGS[lang]?.[key] ?? STRINGS.en[key];
}

export function cropLabel(lang: Language, crop?: string): string {
  if (crop === "potato") return t(lang, "potato");
  if (crop === "wheat") return t(lang, "wheat");
  if (crop === "paddy") return t(lang, "paddy");
  return crop ?? "";
}
