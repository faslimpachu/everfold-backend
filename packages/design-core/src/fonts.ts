import manifest from './fonts.json';

export interface FontDefinition {
  family: string;
  category: 'serif' | 'sans' | 'display' | 'script';
  /** Studio library categories, e.g. editorial, luxury, handwritten, malayalam */
  tags?: string[];
  files: { normal: string; bold?: string };
  license: string;
  complexScript?: boolean;
}

export const FONTS: readonly FontDefinition[] = manifest.fonts as FontDefinition[];
export const FONT_FAMILIES: readonly string[] = FONTS.map((f) => f.family);
export const DEFAULT_FONT = 'Inter';

export function getFont(family: string): FontDefinition | undefined {
  return FONTS.find((f) => f.family === family);
}

export function supportsBold(family: string): boolean {
  return Boolean(getFont(family)?.files.bold);
}

/** CSS @font-face declarations pointing at the shared TTFs served from /fonts. */
export function fontFaceCss(basePath = '/fonts'): string {
  return FONTS.flatMap((f) =>
    (Object.entries(f.files) as [string, string][]).map(
      ([weight, file]) =>
        `@font-face{font-family:'${f.family}';src:url('${basePath}/${file}') format('truetype');font-weight:${weight === 'bold' ? 700 : 400};font-style:normal;font-display:swap;}`,
    ),
  ).join('\n');
}

export const PT_TO_MM = 25.4 / 72;

export const FONT_TAGS: { id: string; label: string }[] = [
  { id: 'standard', label: 'Standard' },
  { id: 'premium', label: 'Premium' },
  { id: 'professional', label: 'Professional' },
  { id: 'creative', label: 'Creative' },
  { id: 'modern-sans', label: 'Modern Sans' },
  { id: 'elegant-serif', label: 'Elegant Serif' },
  { id: 'editorial', label: 'Editorial' },
  { id: 'luxury', label: 'Luxury' },
  { id: 'minimal', label: 'Minimal' },
  { id: 'handwritten', label: 'Handwritten' },
  { id: 'script', label: 'Script' },
  { id: 'display', label: 'Display' },
  { id: 'vintage', label: 'Vintage' },
  { id: 'decorative', label: 'Decorative' },
  { id: 'malayalam', label: 'Malayalam' },
];
