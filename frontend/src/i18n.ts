import i18n from "i18next";
import { initReactI18next } from "react-i18next";
import languagesMeta from "./locales/languages.json";
import type { LanguageMeta } from "./types";

const localeModules = import.meta.glob("./locales/*.json", { eager: true }) as Record<
  string,
  { default: Record<string, unknown> }
>;

const resources: Record<string, { translation: Record<string, unknown> }> = {};
for (const [path, mod] of Object.entries(localeModules)) {
  const filename = path.split("/").pop()?.replace(".json", "");
  if (filename && filename !== "languages") {
    resources[filename] = { translation: mod.default ?? (mod as unknown as Record<string, unknown>) };
  }
}

export const SUPPORTED_LANGUAGES: LanguageMeta[] = languagesMeta as LanguageMeta[];

export function applyLanguageEffects(code: string) {
  const meta = SUPPORTED_LANGUAGES.find((l) => l.code === code) || SUPPORTED_LANGUAGES[0];
  document.documentElement.lang = meta.code;
  document.documentElement.dir = meta.rtl ? "rtl" : "ltr";
  document.body.style.fontFamily = meta.font;
  localStorage.setItem("agriconnect_lang", meta.code);
}

const savedLang = localStorage.getItem("agriconnect_lang") || "en";

i18n.use(initReactI18next).init({
  resources,
  lng: resources[savedLang] ? savedLang : "en",
  fallbackLng: "en",
  interpolation: { escapeValue: false },
});

applyLanguageEffects(i18n.language);

export default i18n;
