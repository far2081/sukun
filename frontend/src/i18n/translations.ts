export type UILanguage = "en" | "ur";

export const translations = {
  en: {
    brand: "Sukun",
    tagline: "Calm, private AI emotional support",
    disclosure:
      "AI Emotional Support Companion — Not a licensed human therapist, medical provider, or emergency service. Does not diagnose, prescribe medication, or promise cures.",
    crisisBanner:
      "If you are in immediate danger or thinking of harming yourself or others, please contact your local emergency services or a trusted person right away.",
    nav: {
      dashboard: "Dashboard",
      newSession: "New Session",
      history: "History",
      settings: "Settings",
      login: "Sign In",
      register: "Get Started",
      logout: "Sign Out",
    },
    landing: {
      heroTitle: "A quiet space to feel heard, steadied, and supported.",
      heroSubtitle:
        "Guided by person-centered listening, emotional validation, and a gentle journey from Emotional Safety to Strength and Independence.",
      startTrial: "Start 30-Minute Free Trial",
      signIn: "Sign In",
      journeyTitle: "Support → Strength → Independence",
      comingSoonVoice: "Voice-to-Voice Companion (Coming Soon)",
      comingSoonVoiceDesc:
        "Natural spoken conversations are planned for a future release and are not yet active.",
      comingSoonBilling: "Flexible Plans & Billing (Coming Soon)",
      comingSoonBillingDesc:
        "Every account begins with a 30-minute server-tracked free trial. Paid plans are coming soon.",
    },
  },
  ur: {
    brand: "سکون",
    tagline: "پُرسکون اور نجی AI جذباتی سہارا",
    disclosure:
      "یہ ایک AI جذباتی سہارا فراہم کرنے والا ساتھی ہے، لائسنس یافتہ معالج یا ہنگامی سروس نہیں۔ یہ کوئی طبی تشخیص، دوا تجویز یا علاج کی ضمانت نہیں دیتا۔",
    crisisBanner:
      "اگر آپ فوری خطرے میں ہیں یا خود کو یا کسی اور کو نقصان پہنچانے کا سوچ رہے ہیں، تو براہِ کرم فوراً مقامی ایمرجنسی سروسز یا کسی قابلِ اعتماد شخص سے رابطہ کریں۔",
    nav: {
      dashboard: "ڈیش بورڈ",
      newSession: "نیا سیشن",
      history: "گزشتہ سیشنز",
      settings: "ترتیبات",
      login: "سائن ان",
      register: "اکاؤنٹ بنائیں",
      logout: "لاگ آؤٹ",
    },
    landing: {
      heroTitle: "ایک پُرسکون جگہ جہاں آپ کی بات توجہ اور ہمدردی سے سنی جائے۔",
      heroSubtitle:
        "جذباتی تحفظ، ہمدردانہ گفتگو، اور سہارا → مضبوطی → خودمختاری کے تدریجی سفر پر مبنی رہنمائی۔",
      startTrial: "30 منٹ کا مفت ٹرائل شروع کریں",
      signIn: "سائن ان کریں",
      journeyTitle: "سہارا ← مضبوطی ← خودمختاری",
      comingSoonVoice: "وائس ٹو وائس گفتگو (جلد آ رہا ہے)",
      comingSoonVoiceDesc:
        "آواز کے ذریعے گفتگو آئندہ مرحلے میں شامل کی جائے گی اور فی الحال فعال نہیں ہے۔",
      comingSoonBilling: "سبسکرپشن اور ادائیگی (جلد آ رہا ہے)",
      comingSoonBillingDesc:
        "ہر صارف کو سرور پر محفوظ 30 منٹ کا مفت ٹرائل ملتا ہے۔ ادائیگی کے پلانز جلد شامل کیے جائیں گے۔",
    },
  },
} as const;
