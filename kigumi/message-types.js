/**
 * The messages the viewer and the extension send each other.
 *
 * DECLARED, because neither side could see the other. Types were string
 * literals in both, related by nothing, so a handler could go on existing for a
 * message nobody sent and a message could be sent that nobody handled -- both
 * of which had happened, and neither of which anything could say.
 *
 * The declaration is not what makes it true; the test beside it is. It reads
 * both sides and reconciles them against this, so a new message has to be
 * written down and a dead one cannot hide.
 */

/** Webview to extension. Handled in frame-view-session's message chain. */
const TO_EXTENSION = Object.freeze([
    'addMeasurement',
    'requestSTLPlacement',
    'updateSTLPlacement',
    'copySTLPlacement',
    'askAgentToFix',
    'assemblyFailureLog',
    'copyAgentPrompt',
    'copySelectionForAI',
    'deleteMeasurement',
    'restoreMeasurement',
    'findCSGAtPoint',
    'hoverFeatureAtPoint',
    'openKigumiOutput',
    'openLogLocation',
    'openOutputChannel',
    'promptAgent',
    'removeExtraAccessories',
    'requestCSGByPath',
    'requestCSGTree',
    'requestDebugDrawing',
    'requestDrawingFromSelection',
    'requestDrawingLines',
    'requestDrawings',
    'requestExportFiles',
    'requestExportMember',
    'requestFeatureHighlights',
    'requestInstallCadqueryOcp',
    'requestRefresh',
    'requestSaveDrawings',
    'exportDrawingSvg',
    'exportDrawingPng',
    'requestSaveViewerSettings',
    'runTool',
    'saveParameters',
    'selectionChanged',
    'setBetaFeature',
    'setDrawingLayout',
    'setRefreshOptions',
    'updateMeasurement',
    'viewerLog',
]);

/**
 * Webview to extension, answered by a round trip rather than the chain.
 *
 * requestWebviewRoundTrip matches these by `resultType` against the request it
 * sent, so they never reach the `message.type ===` chain and must not be
 * expected there.
 */
const TO_EXTENSION_REPLIES = Object.freeze([
    'capturePanelSnapshotResult',
    'captureScreenshotResult',
]);

/** Sidebar page to host. Handled in sidebar-controller's handleMessage. */
const SIDEBAR_TO_HOST = Object.freeze([
    'sidebarExpand',
    'sidebarMoreOptions',
    'sidebarReady',
    'sidebarRefresh',
    'sidebarRun',
    'sidebarSelect',
    'sidebarSetOption',
    'sidebarToggleGroup',
]);

module.exports = { TO_EXTENSION, TO_EXTENSION_REPLIES, SIDEBAR_TO_HOST };
