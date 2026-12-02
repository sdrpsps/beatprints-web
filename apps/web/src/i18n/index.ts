import i18n from "i18next"
import LanguageDetector from "i18next-browser-languagedetector"
import { initReactI18next } from "react-i18next"

import { languageDetection } from "@/i18n/detection"
import { languageFromPath } from "@/i18n/home"
import {
  defaultLanguage,
  normalizeLanguage,
  resources,
  supportedLanguages,
} from "@/i18n/resources"

void i18n.use(LanguageDetector).use(initReactI18next).init({
  resources,
  supportedLngs: supportedLanguages,
  fallbackLng: defaultLanguage,
  load: "currentOnly",
  detection: languageDetection,
  interpolation: { escapeValue: false },
  react: { useSuspense: false },
})

function syncDocumentLanguage(language: string) {
  const locale = normalizeLanguage(language)
  document.documentElement.lang = locale
  const robots = document.querySelector('meta[name="robots"]')
  robots?.setAttribute("content", window.location.pathname === "/"
    ? "index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1"
    : "noindex, follow")
}

// Keep the canonical homepage URL when the interface language is auto-detected.
syncDocumentLanguage(i18n.resolvedLanguage ?? i18n.language)
i18n.on("languageChanged", syncDocumentLanguage)
window.addEventListener("popstate", () => {
  void i18n.changeLanguage(languageFromPath(window.location.pathname))
})

export default i18n
