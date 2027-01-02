// A joint's render or diagram as a JPEG (see joint-images.ts).
import { readFileSync } from 'node:fs';
import type { APIRoute } from 'astro';
import sharp from 'sharp';
import { IMAGE_WIDTH, allJointImages } from '../../../joint-images';

export function getStaticPaths() {
  return allJointImages().map((image) => ({ params: { name: image.name }, props: { source: image.source } }));
}

/** Return `svg` without its ink wobble and paper grain: too faint to see here, and seconds each to draw. */
function withoutTexture(svg: string): string {
  return svg.replace(/ filter="url\(#ink-wobble\)"/g, '').replace(/<rect [^>]*filter="url\(#paper-grain\)"[^>]*\/>/g, '');
}

export const GET: APIRoute = async ({ props }) => {
  const svg = withoutTexture(readFileSync(props.source, 'utf8'));
  const jpeg = await sharp(Buffer.from(svg), { density: 144 })
    .resize({ width: IMAGE_WIDTH })
    .flatten({ background: '#ffffff' })
    .jpeg({ quality: 90, chromaSubsampling: '4:4:4', mozjpeg: true })
    .toBuffer();
  return new Response(new Uint8Array(jpeg), { headers: { 'Content-Type': 'image/jpeg' } });
};
