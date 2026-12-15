import type { CollectionDef } from '../types';
import { bauhausDays } from './bauhaus-days';
import { filmJournal } from './film-journal';
import { goldenHours } from './golden-hours';
import { herbarium } from './herbarium';
import { littleChapters } from './little-chapters';
import { meridian } from './meridian';
import { monolith } from './monolith';
import { riviera } from './riviera';
import { twelveMonthsOfUs } from './twelve-months-of-us';
import { twentySeven } from './twenty-seven';

/** Phase-3 pilot: two collections per category, five A5 portrait and five A5 landscape. */
export const PILOT_COLLECTIONS: CollectionDef[] = [
  goldenHours, // family · landscape
  littleChapters, // family · portrait
  twelveMonthsOfUs, // couples · portrait
  filmJournal, // couples · landscape
  meridian, // corporate · landscape
  monolith, // corporate · portrait
  riviera, // lifestyle · portrait
  herbarium, // lifestyle · landscape
  twentySeven, // typography · portrait
  bauhausDays, // typography · landscape
];
