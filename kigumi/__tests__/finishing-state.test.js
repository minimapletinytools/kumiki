const { FrameViewSession } = require('../frame-view-session');

/** A view session whose posts to the viewer and log lines go to fakes. */
function fakeSession() {
    const posted = [];
    const fake = {
        filePath: '/p/frame.py', slotName: 'main', isDisposed: false, _finishingJobId: null,
        panel: { postMessage: (message) => { posted.push(message); return Promise.resolve(); } },
        log: jest.fn(), _refreshDrawingsSoon: jest.fn(),
    };
    for (const name of ['_postToWebview', '_postFinishingState', '_handleFinishingJobEvent']) {
        fake[name] = FrameViewSession.prototype[name].bind(fake);
    }
    const finishing = () => posted.filter((message) => message.type === 'finishingState').map((message) => message.running);
    return { fake, finishing };
}

const event = (type, jobId, fields = {}) => ({ type, kind: 'finishing', slot: 'main', jobId, ...fields });

describe('the viewer is told while the frame\'s finishing job runs', () => {
    test('on when the job starts, off when it ends however it ends', () => {
        for (const end of ['job_result', 'job_failed', 'job_cancelled']) {
            const { fake, finishing } = fakeSession();
            fake._handleFinishingJobEvent(event('job_started', 'finishing-1'));
            fake._handleFinishingJobEvent(event('job_progress', 'finishing-1', { drawing: 'plan' }));
            fake._handleFinishingJobEvent(event(end, 'finishing-1', { error: {}, result: {} }));
            expect(finishing()).toEqual([true, false]);
        }
    });

    test('a reload\'s cancelled job ending after the new one starts leaves it on', () => {
        const { fake, finishing } = fakeSession();
        fake._handleFinishingJobEvent(event('job_started', 'finishing-1'));
        fake._handleFinishingJobEvent(event('job_started', 'finishing-2'));
        fake._handleFinishingJobEvent(event('job_cancelled', 'finishing-1'));
        expect(finishing()).toEqual([true, true]);
        fake._handleFinishingJobEvent(event('job_result', 'finishing-2', { result: { drawings: [] } }));
        expect(finishing()).toEqual([true, true, false]);
    });
});
