/**
 * Generates development seed templates for the API from the built-in presets.
 * Output: apps/api/apps/design_templates/seed/templates.json
 * Run: npm run gen:templates
 */
import { writeFileSync, mkdirSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { FORMATS, pageSpecFor } from '../src/formats';
import { TEMPLATE_PRESETS, buildTemplateDocument } from '../src/templates';
import { designDocumentSchema } from '../src/document/schema';
import { buildCollection } from './template-collection';

const here = dirname(fileURLToPath(import.meta.url));
const out = resolve(here, '../../../apps/api/apps/design_templates/seed/templates.json');

const templates = TEMPLATE_PRESETS.flatMap((preset) =>
  preset.formats
    .filter((f) => f in FORMATS)
    .map((formatCode) => {
      const doc = buildTemplateDocument(preset, formatCode, pageSpecFor(formatCode));
      designDocumentSchema.parse(doc);
      return {
        slug: `${preset.slug}-${formatCode.toLowerCase().replace('_', '-')}`,
        preset: preset.slug,
        name: preset.name,
        category: preset.category,
        description: preset.description,
        formatCode,
        featured: Boolean(preset.featured),
        palette: [preset.theme.text, preset.theme.primary, preset.theme.accent, preset.theme.muted, preset.theme.background],
        fonts: Array.from(new Set([preset.theme.headingFont, preset.theme.bodyFont])),
        document: doc,
      };
    }),
);

// EVERFOLD template collection: 52 distinct layouts × 8 design directions, per format
for (const formatCode of Object.keys(FORMATS)) {
  for (const t of buildCollection(formatCode, pageSpecFor(formatCode))) {
    const res = designDocumentSchema.safeParse(t.document);
    if (!res.success) throw new Error(`${t.slug}: ${JSON.stringify(res.error.issues.slice(0, 2))}`);
    templates.push(t as (typeof templates)[number]);
  }
}

mkdirSync(dirname(out), { recursive: true });
writeFileSync(out, JSON.stringify({ generatedBy: 'packages/design-core/scripts/generate-seed-templates.ts', templates }));
console.log(`Wrote ${templates.length} templates to ${out}`);
