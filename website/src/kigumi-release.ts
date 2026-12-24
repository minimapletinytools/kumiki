// The Kigumi release the download links point at: the newest one with every installer attached.
// release.yml redeploys the site once a release's installers are attached.
import { execSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';

const repo = 'minimapletinytools/kumiki';
const installers = (version: string) => ({
  macArm: `Kigumi-${version}-mac-arm64.dmg`,
  macIntel: `Kigumi-${version}-mac-x64.dmg`,
  windows: `Kigumi-${version}-windows-setup.exe`,
  linuxDeb: `Kigumi-${version}-linux-amd64.deb`,
  linuxArmDeb: `Kigumi-${version}-linux-arm64.deb`,
  linuxAppImage: `Kigumi-${version}-linux-x86_64.AppImage`,
  linuxArmAppImage: `Kigumi-${version}-linux-arm64.AppImage`,
});

interface Release {
  tag_name: string;
  draft: boolean;
  prerelease: boolean;
  assets: { name: string }[];
}

async function latestCompleteRelease(): Promise<string> {
  const token = process.env.GITHUB_TOKEN;
  const response = await fetch(`https://api.github.com/repos/${repo}/releases?per_page=100`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
    signal: AbortSignal.timeout(20_000),
  });
  if (!response.ok) {
    throw new Error(`GitHub's list of releases: ${response.status}`);
  }
  const versions = ((await response.json()) as Release[])
    .filter((release) => /^kigumi-v\d+\.\d+\.\d+$/.test(release.tag_name) && !release.draft && !release.prerelease)
    .map((release) => ({ version: release.tag_name.replace('kigumi-v', ''), names: release.assets.map((asset) => asset.name) }))
    .filter(({ version, names }) => Object.values(installers(version)).every((name) => names.includes(name)))
    .map(({ version }) => version)
    .sort((a, b) => b.localeCompare(a, 'en', { numeric: true }));
  if (versions.length === 0) {
    throw new Error('No Kigumi release has every installer');
  }
  return versions[0];
}

function latestTag(): string | null {
  try {
    const tag = execSync("git tag --list 'kigumi-v*' --sort=-v:refname", { encoding: 'utf8' }).split('\n')[0].trim();
    return tag || null;
  } catch {
    return null;
  }
}

// Without tags (a shallow checkout), the version in kigumi/package.json.
function packageVersion(): string {
  return JSON.parse(readFileSync(resolve(process.cwd(), '../kigumi/package.json'), 'utf8')).version;
}

// A deploy fails without GitHub's answer, leaving the site as it was. Elsewhere the newest tag will do.
async function releaseVersion(): Promise<string> {
  try {
    return await latestCompleteRelease();
  } catch (error) {
    if (process.env.GITHUB_ACTIONS) {
      throw error;
    }
    console.warn(`[kigumi-release] ${error}. Using the newest tag, whose installers may be missing.`);
    return latestTag()?.replace(/^kigumi-v/, '') ?? packageVersion();
  }
}

export const kigumiVersion: string = await releaseVersion();
const downloads = `https://github.com/${repo}/releases/download/kigumi-v${kigumiVersion}`;
const names = installers(kigumiVersion);

export const releasePage = `https://github.com/${repo}/releases/tag/kigumi-v${kigumiVersion}`;
export const appDownloads = {
  macArm: `${downloads}/${names.macArm}`,
  macIntel: `${downloads}/${names.macIntel}`,
  windows: `${downloads}/${names.windows}`,
  linuxDeb: `${downloads}/${names.linuxDeb}`,
  linuxArmDeb: `${downloads}/${names.linuxArmDeb}`,
  linuxAppImage: `${downloads}/${names.linuxAppImage}`,
  linuxArmAppImage: `${downloads}/${names.linuxArmAppImage}`,
};
export const marketplace = 'https://marketplace.visualstudio.com/items?itemName=minimaple.kigumi';
export const openVsx = 'https://open-vsx.org/extension/minimaple/kigumi';
