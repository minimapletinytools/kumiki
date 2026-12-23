const { holdMessagesUntilListening } = require('../viewer');

function fakeSurface() {
    const listeners = new Set();
    const disposers = [];
    const posted = [];
    return {
        posted,
        say: (message) => [...listeners].forEach((listener) => listener(message)),
        close: () => disposers.forEach((callback) => callback()),
        postMessage: (message) => { posted.push(message); return Promise.resolve(true); },
        onMessage: (callback) => { listeners.add(callback); return { dispose: () => listeners.delete(callback) }; },
        onDispose: (callback) => { disposers.push(callback); return { dispose() {} }; },
    };
}

const READY = { type: 'viewerLog', event: 'viewer-ready' };

describe('holdMessagesUntilListening', () => {
    beforeEach(() => jest.useFakeTimers());
    afterEach(() => jest.useRealTimers());

    test('holds what is posted until the view says it is listening, then sends it in order', async () => {
        const surface = holdMessagesUntilListening(fakeSurface());
        const first = surface.postMessage({ n: 1 });
        const second = surface.postMessage({ n: 2 });
        surface.say({ type: 'viewerLog', event: 'something else' });
        await Promise.resolve();
        expect(surface.posted).toEqual([]);

        surface.say(READY);
        await expect(Promise.all([first, second])).resolves.toEqual([true, true]);
        expect(surface.posted).toEqual([{ n: 1 }, { n: 2 }]);
    });

    test('sends straight away once the view is listening', async () => {
        const surface = holdMessagesUntilListening(fakeSurface());
        surface.say(READY);
        await surface.postMessage({ n: 3 });
        expect(surface.posted).toEqual([{ n: 3 }]);
    });

    test('sends what it held if the view never says so', async () => {
        const surface = holdMessagesUntilListening(fakeSurface(), 500);
        const sent = surface.postMessage({ n: 4 });
        jest.advanceTimersByTime(499);
        await Promise.resolve();
        expect(surface.posted).toEqual([]);
        jest.advanceTimersByTime(1);
        await sent;
        expect(surface.posted).toEqual([{ n: 4 }]);
    });

    test('sends nothing to a view closed before it listened', async () => {
        const surface = holdMessagesUntilListening(fakeSurface(), 500);
        surface.postMessage({ n: 5 });
        surface.close();
        jest.advanceTimersByTime(1000);
        await Promise.resolve();
        expect(surface.posted).toEqual([]);
    });
});
