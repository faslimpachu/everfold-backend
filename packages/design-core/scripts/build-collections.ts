/**
 * Builds the EVERFOLD art-directed collections into editor documents + metadata.
 * Output: apps/api/apps/design_templates/seed/collections/pilot.json
 * Run: npx tsx scripts/build-collections.ts
 */
import { mkdirSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { designDocumentSchema } from '../src/document/schema';
import { FONT_FAMILIES } from '../src/fonts';
import { FORMATS } from '../src/formats';
import { CATEGORY_LABELS, COLLECTION_TEMPLATE_VERSION, PILOT_COLLECTIONS, buildCollectionDocument, sampleEventsFor } from '../src/collections';

const here = dirname(fileURLToPath(import.meta.url));
const out = resolve(here, '../../../apps/api/apps/design_templates/seed/collections/pilot.json');

const only = process.argv[2];
const collections = PILOT_COLLECTIONS.filter((d) => !only || d.slug === only).map((def) => {
  const built = buildCollectionDocument(def);
  const res = designDocumentSchema.safeParse(built.document);
  if (!res.success) throw new Error(`${def.slug}: ${JSON.stringify(res.error.issues.slice(0, 3), null, 1)}`);
  const fonts = new Set<string>();
  for (const p of built.document.pages)
    for (const e of p.elements) {
      if (e.type === 'text') fonts.add(e.fontFamily);
      if (e.type === 'calendarGrid') fonts.add(e.style.fontFamily);
    }
  for (const f of fonts) if (!FONT_FAMILIES.includes(f)) throw new Error(`${def.slug}: font ${f} is not print-licensed`);
  const fmt = FORMATS[def.formatCode]!;
  return {
    templateId: `everfold.${def.slug}`,
    slug: def.slug,
    name: def.name,
    tagline: def.tagline,
    description: def.description,
    category: def.category,
    categoryName: CATEGORY_LABELS[def.category],
    style: def.style,
    formatCode: def.formatCode,
    orientation: fmt.orientation,
    dimensionsMm: { width: fmt.widthMm, height: fmt.heightMm, bleed: fmt.bleedMm, safe: fmt.safeMm, binding: fmt.bindingMm ?? 0 },
    supportedYear: built.document.calendar.year,
    palette: def.palette,
    fonts: { ...def.fonts, all: [...fonts].sort() },
    editablePhotoCount: built.photoSlots.total,
    photoSlots: built.photoSlots,
    coverPage: true,
    monthlyPages: 12,
    closingPage: Boolean(def.closing),
    eventStyle: def.eventStyle,
    tags: def.tags,
    status: 'draft',
    version: COLLECTION_TEMPLATE_VERSION,
    preview: { image: `previews/${def.slug}/cover.png`, thumbnail: `previews/${def.slug}/thumb.png` },
    samplePhotos: built.samples,
    sampleEvents: sampleEventsFor(def),
    document: built.document,
  };
});

mkdirSync(dirname(out), { recursive: true });
writeFileSync(out, JSON.stringify({ generatedBy: 'packages/design-core/scripts/build-collections.ts', collections }, null, 0));
console.log(`Wrote ${collections.length} collections → ${out}`);
