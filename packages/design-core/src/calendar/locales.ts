/**
 * Locale packs for calendar labels. Gregorian months only; Malayalam is provided as
 * translated Gregorian month/weekday names (not the Kollavarsham calendar).
 */
export type CalendarLocale = 'en' | 'ml';

export interface LocalePack {
  code: CalendarLocale;
  label: string;
  months: readonly string[];
  monthsShort: readonly string[];
  /** Index 0 = Sunday */
  weekdays: readonly string[];
  weekdaysShort: readonly string[];
  /** Index 0 = Sunday, compact labels for small calendar grids */
  weekdaysMin: readonly string[];
  /** Font family that can render this script (must exist in the font registry) */
  scriptFont: string | null;
}

export const LOCALES: Record<CalendarLocale, LocalePack> = {
  en: {
    code: 'en',
    label: 'English',
    months: ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'],
    monthsShort: ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'],
    weekdays: ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'],
    weekdaysShort: ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'],
    weekdaysMin: ['S', 'M', 'T', 'W', 'T', 'F', 'S'],
    scriptFont: null,
  },
  ml: {
    code: 'ml',
    label: 'Malayalam (beta)',
    months: ['ജനുവരി', 'ഫെബ്രുവരി', 'മാർച്ച്', 'ഏപ്രിൽ', 'മേയ്', 'ജൂൺ', 'ജൂലൈ', 'ഓഗസ്റ്റ്', 'സെപ്റ്റംബർ', 'ഒക്ടോബർ', 'നവംബർ', 'ഡിസംബർ'],
    monthsShort: ['ജനു', 'ഫെബ്രു', 'മാർ', 'ഏപ്രി', 'മേയ്', 'ജൂൺ', 'ജൂലൈ', 'ഓഗ', 'സെപ്റ്റ', 'ഒക്ടോ', 'നവം', 'ഡിസം'],
    weekdays: ['ഞായർ', 'തിങ്കൾ', 'ചൊവ്വ', 'ബുധൻ', 'വ്യാഴം', 'വെള്ളി', 'ശനി'],
    weekdaysShort: ['ഞായർ', 'തിങ്കൾ', 'ചൊവ്വ', 'ബുധൻ', 'വ്യാഴം', 'വെള്ളി', 'ശനി'],
    weekdaysMin: ['ഞാ', 'തി', 'ചൊ', 'ബു', 'വ്യാ', 'വെ', 'ശ'],
    scriptFont: 'Noto Sans Malayalam',
  },
};

export function getLocale(code: string | undefined | null): LocalePack {
  return code && code in LOCALES ? LOCALES[code as CalendarLocale] : LOCALES.en;
}
