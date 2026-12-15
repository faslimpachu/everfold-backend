/**
 * Font-combination text designs for the customer studio: ready-made headline blocks that each pair two or three
 * library fonts with deliberate sizes, tracking and case. Inserting one adds a group of separate, fully editable
 * text layers (words, font, size, colour), coloured from the design's own theme so they sit with any template.
 * Every font here is in fonts.json (print-licensed); a test enforces it.
 */
import { newId } from '../document/factory';
import { makeText } from '../document/factory';
import type { PageSpec, TextElement, Theme } from '../document/types';

export type ComboColor = 'text' | 'muted' | 'accent' | 'primary';

export interface ComboLine {
  text: string;
  font: string;
  /** Point size at A5 width; scaled to the page. */
  size: number;
  /** Top of the line as a fraction of the block height, and its height. */
  y: number;
  h: number;
  align?: 'left' | 'center' | 'right';
  spacing?: number;
  uppercase?: boolean;
  weight?: 'normal' | 'bold';
  color?: ComboColor;
  lineHeight?: number;
}

export interface TextCombo {
  id: string;
  name: string;
  category: string;
  /** Block width as a fraction of the page width. */
  w: number;
  lines: ComboLine[];
}

export const TEXT_COMBO_CATEGORIES = ['Family', 'Love', 'Wedding', 'Birthday', 'Baby', 'Festive', 'Corporate', 'Minimal', 'Luxury', 'Retro', 'Playful', 'Quotes'] as const;

/* Compact builders for the recurring structures. */
const C = (align: ComboLine['align'] = 'center') => align;

/** Small kicker, large title, short line under it. */
function stack(id: string, name: string, category: string, kicker: [string, string], title: [string, string, number], foot: [string, string], o: { titleCaps?: boolean; titleWeight?: 'normal' | 'bold'; align?: ComboLine['align']; w?: number; tracking?: number; accentTitle?: boolean } = {}): TextCombo {
  const align = o.align ?? C();
  return {
    id,
    name,
    category,
    w: o.w ?? 0.78,
    lines: [
      { text: kicker[0], font: kicker[1], size: 8.5, y: 0, h: 0.14, align, spacing: o.tracking ?? 4, uppercase: true, color: 'muted' },
      { text: title[0], font: title[1], size: title[2], y: 0.16, h: 0.6, align, uppercase: o.titleCaps, weight: o.titleWeight, lineHeight: 1, color: o.accentTitle ? 'accent' : 'text' },
      { text: foot[0], font: foot[1], size: 9.5, y: 0.8, h: 0.18, align, color: 'muted' },
    ],
  };
}

/** Script word crossing a line of tracked capitals. */
function scriptOver(id: string, name: string, category: string, script: [string, string, number], caps: [string, string], foot?: [string, string]): TextCombo {
  return {
    id,
    name,
    category,
    w: 0.76,
    lines: [
      { text: script[0], font: script[1], size: script[2], y: 0, h: 0.56, align: 'center', color: 'accent', lineHeight: 1 },
      { text: caps[0], font: caps[1], size: 11, y: 0.56, h: 0.2, align: 'center', spacing: 6, uppercase: true },
      ...(foot ? [{ text: foot[0], font: foot[1], size: 8.5, y: 0.8, h: 0.16, align: 'center' as const, spacing: 2, color: 'muted' as const }] : []),
    ],
  };
}

/** Oversized numeral with a label beside/below (dates, years, ages). */
function numeral(id: string, name: string, category: string, num: [string, string], label: [string, string], sub: [string, string], weight: 'normal' | 'bold' = 'normal'): TextCombo {
  return {
    id,
    name,
    category,
    w: 0.6,
    lines: [
      { text: num[0], font: num[1], size: 72, y: 0, h: 0.62, align: 'center', weight, lineHeight: 0.95, color: 'accent' },
      { text: label[0], font: label[1], size: 12, y: 0.64, h: 0.18, align: 'center', spacing: 5, uppercase: true },
      { text: sub[0], font: sub[1], size: 9, y: 0.83, h: 0.15, align: 'center', color: 'muted' },
    ],
  };
}

/** Quote and attribution. */
function quote(id: string, name: string, text: [string, string, number], by: [string, string], o: { italicCaps?: boolean; align?: ComboLine['align'] } = {}): TextCombo {
  const align = o.align ?? 'center';
  return {
    id,
    name,
    category: 'Quotes',
    w: 0.74,
    lines: [
      { text: text[0], font: text[1], size: text[2], y: 0, h: 0.74, align, lineHeight: 1.2 },
      { text: by[0], font: by[1], size: 8.5, y: 0.8, h: 0.16, align, spacing: 3, uppercase: true, color: 'muted' },
    ],
  };
}

export const TEXT_COMBOS: TextCombo[] = [
  // Family
  stack('fam-our-year', 'Our year', 'Family', ['The family calendar', 'Montserrat'], ['Our Little World', 'Playfair Display', 34], ['Twelve months of everyday magic', 'Lora']),
  scriptOver('fam-home', 'Home sweet home', 'Family', ['Home', 'Great Vibes', 58], ['Sweet home', 'Cinzel'], ['The Menon family · 2027', 'Lora']),
  stack('fam-together', 'Together', 'Family', ['Est. 2015', 'Josefin Sans'], ['TOGETHER', 'Bebas Neue', 48], ['is our favourite place to be', 'Caveat'], { tracking: 6 }),
  stack('fam-chapters', 'New chapters', 'Family', ['Volume seven', 'Manrope'], ['New Chapters', 'Fraunces', 36], ['Written by all of us', 'Manrope'], { align: 'left' }),
  scriptOver('fam-memories', 'Making memories', 'Family', ['memories', 'Pacifico', 40], ['Made at home', 'Raleway'], ['2027', 'Raleway']),
  // Love
  scriptOver('love-us', 'Just us', 'Love', ['Just Us', 'Allura', 62], ['Twelve months of love', 'Marcellus'], ['Anu & Rahul', 'Marcellus']),
  stack('love-always', 'Always', 'Love', ['Since 2019', 'Italiana'], ['ALWAYS', 'Bodoni Moda', 44], ['you and me, every month', 'Cormorant Infant'], { tracking: 8 }),
  stack('love-story', 'Our story', 'Love', ['Chapter 08', 'Urbanist'], ['Our Story', 'Instrument Serif', 46], ['still being written', 'Urbanist']),
  scriptOver('love-amore', 'Amore', 'Love', ['Amore', 'Pinyon Script', 60], ['Forever & always', 'Bellefair']),
  stack('love-you-me', 'You & me', 'Love', ['a calendar for two', 'DM Sans'], ['you & me', 'Sacramento', 64], ['365 days of us', 'DM Sans'], { accentTitle: true }),
  // Wedding
  scriptOver('wed-mr-mrs', 'Mr & Mrs', 'Wedding', ['Mr & Mrs', 'Parisienne', 54], ['Nair', 'Cinzel'], ['Married 14 · 02 · 2026', 'Cormorant Garamond']),
  stack('wed-first-year', 'First year', 'Wedding', ['The first year of', 'Gilda Display'], ['Forever', 'Great Vibes', 56], ['Arun & Meera', 'Gilda Display'], { accentTitle: true }),
  stack('wed-vows', 'Vows', 'Wedding', ['With love', 'Prata'], ['I Do', 'Playfair Display', 60], ['and we still do, every day', 'EB Garamond']),
  stack('wed-save', 'Save the date', 'Wedding', ['Save the date', 'Josefin Sans'], ['24 · 11 · 27', 'Bodoni Moda', 40], ['Kochi, Kerala', 'Josefin Sans'], { tracking: 6 }),
  // Birthday
  numeral('bday-30', 'Thirty', 'Birthday', ['30', 'Abril Fatface'], ['Happy birthday', 'Montserrat'], ['and many more', 'Caveat']),
  stack('bday-party', 'Party', 'Birthday', ['It’s a', 'Fredoka'], ['PARTY', 'Shrikhand', 52], ['cake at 7, dancing at 8', 'Fredoka'], { accentTitle: true }),
  scriptOver('bday-cheers', 'Cheers', 'Birthday', ['Cheers!', 'Lobster', 54], ['To another year', 'Oswald'], ['Ammu turns 10', 'Oswald']),
  stack('bday-hbd', 'Happy birthday', 'Birthday', ['make a wish', 'Quicksand'], ['Happy Birthday', 'Playball', 44], ['love from all of us', 'Quicksand'], { accentTitle: true }),
  // Baby
  stack('baby-hello', 'Hello world', 'Baby', ['Hello', 'Nunito'], ['little one', 'Kalam', 48], ['born 03 · 06 · 2026', 'Nunito'], { accentTitle: true }),
  numeral('baby-first', 'First year', 'Baby', ['1', 'Fraunces'], ['My first year', 'Nunito'], ['every month a new hello', 'Patrick Hand'], 'bold'),
  scriptOver('baby-sweet', 'Sweet baby', 'Baby', ['sweet pea', 'Indie Flower', 48], ['Our baby girl', 'Quicksand'], ['Aditi · 2027', 'Quicksand']),
  // Festive
  stack('fest-onam', 'Happy Onam', 'Festive', ['Wishing you a', 'Marcellus'], ['Happy Onam', 'Playfair Display', 42], ['from our home to yours', 'Lora'], { accentTitle: true }),
  scriptOver('fest-diwali', 'Diwali', 'Festive', ['Shubh Deepavali', 'Allura', 44], ['Festival of lights', 'Cinzel']),
  stack('fest-christmas', 'Merry Christmas', 'Festive', ['Season’s greetings', 'Josefin Sans'], ['Merry Christmas', 'Great Vibes', 46], ['and a joyful new year', 'Josefin Sans'], { accentTitle: true }),
  stack('fest-eid', 'Eid Mubarak', 'Festive', ['With warm wishes', 'Raleway'], ['Eid Mubarak', 'Prata', 42], ['peace, joy and togetherness', 'Raleway']),
  numeral('fest-new-year', 'New year', 'Festive', ['2027', 'Syne'], ['Happy new year', 'Space Grotesk'], ['make it count', 'Space Grotesk'], 'bold'),
  stack('fest-vishu', 'Happy Vishu', 'Festive', ['Vishu ashamsakal', 'Quicksand'], ['Happy Vishu', 'Fraunces', 42], ['a golden year ahead', 'Quicksand'], { accentTitle: true }),
  // Corporate
  stack('corp-annual', 'Annual calendar', 'Corporate', ['Annual calendar', 'Inter'], ['2027', 'Sora', 64], ['Northwind Logistics Pvt. Ltd.', 'Inter'], { titleWeight: 'bold', align: 'left' }),
  stack('corp-vision', 'Vision', 'Corporate', ['Our vision', 'Work Sans'], ['Build what lasts', 'Space Grotesk', 34], ['Engineering · Design · Delivery', 'Work Sans'], { titleWeight: 'bold', align: 'left' }),
  stack('corp-thank', 'Thank you', 'Corporate', ['With gratitude', 'Figtree'], ['Thank You', 'Outfit', 46], ['for an outstanding year together', 'Figtree'], { titleWeight: 'bold' }),
  stack('corp-milestone', 'Milestone', 'Corporate', ['Celebrating', 'Lexend'], ['25 YEARS', 'Archivo', 46], ['of trusted partnership', 'Lexend'], { titleWeight: 'bold', tracking: 5 }),
  stack('corp-studio', 'Studio', 'Corporate', ['Architecture studio', 'Barlow'], ['FORM & LIGHT', 'Oswald', 40], ['Kochi · Bengaluru · Dubai', 'Barlow'], { align: 'left', tracking: 5 }),
  stack('corp-plan', 'Plan ahead', 'Corporate', ['Plan ahead', 'Urbanist'], ['Twelve months. One focus.', 'Merriweather', 26], ['Q1 · Q2 · Q3 · Q4', 'Urbanist'], { align: 'left' }),
  // Minimal
  stack('min-year', 'Simply 2027', 'Minimal', ['Calendar', 'Inter'], ['twenty twenty-seven', 'Manrope', 24], ['', 'Inter'], { tracking: 8 }),
  stack('min-less', 'Less is more', 'Minimal', ['Note to self', 'Karla'], ['Less, but better.', 'Work Sans', 30], ['Plan softly. Live fully.', 'Karla'], { align: 'left' }),
  stack('min-today', 'Today', 'Minimal', ['', 'Mulish'], ['today', 'Raleway', 50], ['is a good day to begin', 'Mulish']),
  stack('min-slow', 'Slow days', 'Minimal', ['A gentle reminder', 'DM Sans'], ['Slow Days', 'Italiana', 48], ['make the best memories', 'DM Sans'], { tracking: 6 }),
  stack('min-focus', 'Focus', 'Minimal', ['monthly intention', 'Outfit'], ['FOCUS', 'Urbanist', 52], ['one thing at a time', 'Outfit'], { titleWeight: 'bold', tracking: 6 }),
  // Luxury
  stack('lux-maison', 'Maison', 'Luxury', ['Collection privée', 'Cormorant Infant'], ['MAISON', 'Cinzel', 46], ['Est. 2027', 'Cormorant Infant'], { tracking: 8 }),
  stack('lux-gold', 'Golden hour', 'Luxury', ['Volume I', 'Bellefair'], ['Golden Hour', 'Bodoni Moda', 44], ['an edit of light and time', 'Bellefair']),
  scriptOver('lux-belle', 'La belle vie', 'Luxury', ['La belle vie', 'Pinyon Script', 50], ['Atelier calendar', 'Marcellus'], ['Paris · Mumbai', 'Marcellus']),
  stack('lux-noir', 'Noir', 'Luxury', ['The noir edition', 'Gilda Display'], ['NOIR', 'Italiana', 64], ['twenty twenty-seven', 'Gilda Display'], { tracking: 10 }),
  stack('lux-velvet', 'Velvet', 'Luxury', ['Issue 12', 'EB Garamond'], ['Velvet Season', 'Fraunces', 38], ['quiet luxury, every month', 'EB Garamond']),
  // Retro
  stack('retro-groovy', 'Groovy', 'Retro', ['Far out', 'Righteous'], ['Groovy Days', 'Shrikhand', 40], ['peace, love & sunshine', 'Righteous'], { accentTitle: true }),
  stack('retro-diner', 'Diner', 'Retro', ['Open daily', 'Oswald'], ['GOOD TIMES', 'Alfa Slab One', 38], ['since 1987', 'Lobster'], { tracking: 5 }),
  stack('retro-poster', 'Poster', 'Retro', ['Vol. 27', 'Anton'], ['SUMMER', 'Anton', 64], ['of our lives', 'Pacifico'], { tracking: 6 }),
  stack('retro-vintage', 'Vintage', 'Retro', ['Established', 'Libre Baskerville'], ['Vintage', 'Abril Fatface', 52], ['finest moments, aged well', 'Libre Baskerville']),
  // Playful
  stack('play-hey', 'Hey there', 'Playful', ['psst!', 'Fredoka'], ['hey there!', 'Amatic SC', 60], ['it’s gonna be a great year', 'Patrick Hand'], { titleWeight: 'bold', accentTitle: true }),
  stack('play-adventure', 'Adventure', 'Playful', ['Next stop', 'Quicksand'], ['ADVENTURE', 'Unbounded', 30], ['pack snacks, bring friends', 'Shadows Into Light'], { titleWeight: 'bold' }),
  stack('play-sunshine', 'Sunshine', 'Playful', ['good morning', 'Nunito'], ['Sunshine', 'Pacifico', 46], ['you make the days brighter', 'Nunito'], { accentTitle: true }),
  stack('play-doodle', 'Doodle', 'Playful', ['notes & doodles', 'Indie Flower'], ['Big Plans!', 'Kalam', 44], ['tiny steps', 'Indie Flower'], { titleWeight: 'bold' }),
  // Quotes
  quote('q-today', 'Today is a gift', ['“Today is a gift. That’s why it is called the present.”', 'Cormorant Garamond', 20], ['Unknown', 'Montserrat']),
  quote('q-together', 'Together', ['“Wherever we are, together is home.”', 'Instrument Serif', 22], ['Our family', 'Manrope']),
  quote('q-dream', 'Dream big', ['dream big, work hard, stay kind', 'Caveat', 30], ['Note to self', 'Josefin Sans']),
  quote('q-moments', 'Moments', ['Collect moments, not things.', 'Playfair Display', 24], ['2027', 'Raleway']),
  quote('q-love', 'Love', ['“Love is the whole thing. We are only pieces.”', 'EB Garamond', 20], ['Rumi', 'Marcellus']),
  quote('q-begin', 'Begin', ['The secret of getting ahead is getting started.', 'Merriweather', 18], ['Mark Twain', 'Work Sans'], { align: 'left' }),
];

/** Insert a text combo as a group of separate, editable text layers, centred on the page. */
export function instantiateTextCombo(combo: TextCombo, page: PageSpec, theme: Theme): TextElement[] {
  const groupId = newId('grp');
  const w = page.widthMm * combo.w;
  const scale = page.widthMm / 148; // sizes are authored for A5 portrait width
  const tallest = combo.lines.reduce((m, l) => Math.max(m, l.size / l.h), 0);
  const h = tallest * 0.353 * 1.25 * scale;
  const x = (page.widthMm - w) / 2;
  const y = Math.max(page.safeMm, (page.heightMm - h) / 2);
  const colorOf = (c: ComboColor = 'text') => (c === 'muted' ? theme.muted : c === 'accent' ? theme.accent : c === 'primary' ? theme.primary : theme.text);
  return combo.lines
    .filter((l) => l.text.trim())
    .map((l, i) =>
      makeText({
        name: `user:${combo.id}:${i}`,
        groupId,
        x,
        y: y + l.y * h,
        width: w,
        height: Math.max(4, l.h * h),
        text: l.text,
        role: i === 0 && combo.lines.length > 1 ? 'custom' : l.size >= 24 ? 'title' : 'message',
        fontFamily: l.font,
        fontWeight: l.weight ?? 'normal',
        fontSize: Math.max(5, Math.round(l.size * scale)),
        color: colorOf(l.color),
        align: l.align ?? 'center',
        letterSpacing: l.spacing ?? 0,
        uppercase: l.uppercase ?? false,
        lineHeight: l.lineHeight ?? 1.15,
      }),
    );
}
