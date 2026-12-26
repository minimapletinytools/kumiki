/**
 * Noticing a newer Kigumi in the browser: the site's version.json (written by build.mjs) names what
 * is deployed. Checked on start, every half hour and when the page is used (checkSoon), past the
 * browser's cache; a newer one is `available` until the page reloads into it. The site keeps only
 * the newest release's files, so an older page can't open new views.
 */
const { isOlderVersion, isLocalDevKigumiVersion } = require('../../../python-env');

const EVERY_MS = 30 * 60 * 1000;
const FIRST_CHECK_MS = 15 * 1000;
const SOON_MS = 60 * 1000;

function createWebUpdateCheck({ currentVersion, versionUrl, fetchJson, onChange = () => {}, log = () => {}, now = Date.now }) {
    let available = null;
    let checkedAt = -Infinity;
    let timers = [];

    async function check() {
        if (isLocalDevKigumiVersion(currentVersion)) return null;
        checkedAt = now();
        try {
            const { version } = await fetchJson(versionUrl);
            if (typeof version === 'string' && isOlderVersion(currentVersion, version) && version !== available) {
                available = version;
                log(`[web] Kigumi ${version} is out (this page runs ${currentVersion})`);
                onChange(available);
            }
        } catch (error) {
            log(`[web] Checking for a newer Kigumi failed: ${error.message || error}`);
        }
        return available;
    }

    return {
        get available() { return available; },
        check,
        /** Check now, unless one ran in the last minute. */
        checkSoon() {
            return now() - checkedAt < SOON_MS ? Promise.resolve(available) : check();
        },
        start() {
            timers = [setTimeout(check, FIRST_CHECK_MS), setInterval(check, EVERY_MS)];
        },
        stop() {
            clearTimeout(timers[0]);
            clearInterval(timers[1]);
            timers = [];
        },
    };
}

module.exports = { createWebUpdateCheck };
