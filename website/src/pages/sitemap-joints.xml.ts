// Sitemap of the joint pages in each language, with their pictures. public/sitemap.xml has the other pages.
import type { APIRoute } from 'astro';
import joints from '../data/joints.json';
import { type Lang } from '../i18n';
import { jointAlt, jointImages } from '../joint-images';

const site = 'https://kumiki.build';
const langs: Lang[] = ['en', 'ja'];
const pageUrl = (lang: Lang, id: string) => `${site}${lang === 'en' ? '' : '/ja'}/joints/${id}/`;
const escape = (text: string) => text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

export const GET: APIRoute = () => {
  const urls = joints.flatMap((joint) => langs.map((lang) => `  <url>
    <loc>${pageUrl(lang, joint.id)}</loc>
${langs.map((one) => `    <xhtml:link rel="alternate" hreflang="${one}" href="${pageUrl(one, joint.id)}" />`).join('\n')}
${jointImages(joint.id).map((image) => `    <image:image>
      <image:loc>${site}${image.path}</image:loc>
      <image:caption>${escape(jointAlt(lang, joint.id, image.view))}</image:caption>
    </image:image>`).join('\n')}
    <changefreq>monthly</changefreq>
    <priority>0.8</priority>
  </url>`));
  const xml = `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml" xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">
${urls.join('\n')}
</urlset>
`;
  return new Response(xml, { headers: { 'Content-Type': 'application/xml; charset=utf-8' } });
};
