// Each joint's pictures as JPEGs at fixed addresses (/joints/img/<name>.jpg), for search engines and
// link previews, which do little with SVG. pages/joints/img/[name].jpg.ts makes them from the SVGs.
import { existsSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import joints from './data/joints.json';
import { type Lang, fill, strings } from './i18n';

export type JointView = 'assembled' | 'exploded' | 'diagram';
export interface JointImage { view: JointView; name: string; source: string; path: string; width: number; height: number }

export const IMAGE_WIDTH = 1600;

// The build runs in website/.
const assets = resolve(process.cwd(), '../docs/assets');
const sources: Record<JointView, (id: string) => string> = {
  assembled: (id) => `joint-renders/${id}-assembled.svg`,
  exploded: (id) => `joint-renders/${id}-exploded.svg`,
  diagram: (id) => `joint-drawings/${id}.svg`,
};

/** Return the height of the SVG at `source` when it is IMAGE_WIDTH wide, from its viewBox. */
function heightOf(source: string): number {
  const viewBox = /<svg[^>]*\sviewBox="([^"]+)"/.exec(readFileSync(source, 'utf8'));
  if (!viewBox) throw new Error(`${source} has no viewBox`);
  const [, , width, height] = viewBox[1].split(/[\s,]+/).map(Number);
  return Math.round((IMAGE_WIDTH * height) / width);
}

/** Return the pictures `id` has: its assembled render, then exploded and diagram where they exist. */
export function jointImages(id: string): JointImage[] {
  const joint = joints.find((entry) => entry.id === id);
  if (!joint) throw new Error(`No joint ${id} in data/joints.json`);
  const views: JointView[] = ['assembled', ...(joint.exploded ? (['exploded'] as const) : []), 'diagram'];
  return views
    .map((view) => ({ view, source: resolve(assets, sources[view](id)) }))
    .filter(({ source }) => existsSync(source))
    .map(({ view, source }) => {
      const name = `${id}-${view}`;
      return { view, name, source, path: `/joints/img/${name}.jpg`, width: IMAGE_WIDTH, height: heightOf(source) };
    });
}

export function allJointImages(): JointImage[] {
  return joints.flatMap((joint) => jointImages(joint.id));
}

/** Return the alt text of `id`'s `view` picture: its name in `lang`, with its name in the other language. */
export function jointAlt(lang: Lang, id: string, view: JointView): string {
  const title = (one: Lang) => {
    const titles = strings(one).joints.drawingTitles;
    return titles[id as keyof typeof titles];
  };
  const d = strings(lang).joints.detail;
  const other = title(lang === 'en' ? 'ja' : 'en');
  const name = other && other !== title(lang) ? fill(d.otherName, { name: title(lang), other }) : title(lang);
  return fill(d[`${view}Alt`], { name });
}
