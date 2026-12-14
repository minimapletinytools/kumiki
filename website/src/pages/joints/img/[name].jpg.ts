// A joint's render or diagram as a JPEG (see joint-images.ts).
import type { APIRoute } from 'astro';
import sharp from 'sharp';
import { IMAGE_WIDTH, allJointImages } from '../../../joint-images';

export function getStaticPaths() {
  return allJointImages().map((image) => ({ params: { name: image.name }, props: { source: image.source } }));
}

export const GET: APIRoute = async ({ props }) => {
  const jpeg = await sharp(props.source, { density: 144 })
    .resize({ width: IMAGE_WIDTH })
    .flatten({ background: '#ffffff' })
    .jpeg({ quality: 90, chromaSubsampling: '4:4:4', mozjpeg: true })
    .toBuffer();
  return new Response(new Uint8Array(jpeg), { headers: { 'Content-Type': 'image/jpeg' } });
};
