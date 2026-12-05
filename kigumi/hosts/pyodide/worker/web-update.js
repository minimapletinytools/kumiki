/**
 * Noticing a newer Kigumi in the browser: the site's version.json (written by build.mjs) names what
 * is deployed. Checked on start and every half hour, past the browser's cache; a newer one is
 * `available` until the page reloads into it.
 */
const { isOlderVersion, isLocalDevKigumiVersion } = require('../../../python-env');

const EVERY_MS = 30 * 60 * 1000;
const FIRST_CHECK_MS = 15 * 1000;

function createWebUpdateCheck({ currentVersion, versionUrl, fetchJson, onChange = () => {}, log = () => {} }) {
    let available = null;
    let timers = [];

    async function check() {
        if (isLocalDevKigumiVersion(currentVersion)) return null;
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
