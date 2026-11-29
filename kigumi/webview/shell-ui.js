// The messages between a panel and the shell's layout (webview/shell/phone-layout.js), which never
// reach the core: panel-frames.js keeps every `shell-ui:` message a panel sends for the layout.

export const SHELL_UI = Object.freeze({
    /** Shell → panel: { form: 'phone' } once the panel loads in the phone layout. */
    form: 'shell-ui:form',
    /** Shell → viewer: let the browser handle pinches while the phone page is zoomed. */
    pageZoom: 'shell-ui:page-zoom',
    /** Viewer → shell: { sheet, drawing }, whether a panel is open over the view and whether it shows a drawing. */
    viewChrome: 'shell-ui:view-chrome',
    /** Shell → viewer: close the panel open over the view. */
    closeSheet: 'shell-ui:close-sheet',
    /** Shell → viewer: leave the drawing, for 3D. */
    leaveDrawing: 'shell-ui:leave-drawing',
    /** Shell → agent: { expanded } when its sheet opens or closes. */
    agentSheet: 'shell-ui:agent-sheet',
    /** Agent → shell: open the sheet (the text box was tapped). */
    agentExpand: 'shell-ui:agent-expand',
    /** Agent → shell: close the sheet. */
    agentCollapse: 'shell-ui:agent-collapse',
    /** Explorer → shell → agent: { text } to start a prompt with; the shell opens the agent's sheet. */
    agentDraft: 'shell-ui:agent-draft',
    /** Core → agent: open its sheet, where it is one (something was asked from elsewhere). */
    agentOpen: 'shell-ui:agent-open',
    /** Explorer → shell: close the project menu (a row was chosen). */
    closeMenu: 'shell-ui:close-menu',
});

/** Have a touched button show that it is pressed: iOS gives :active only to a page that listens for touches. */
export function showPresses() {
    document.addEventListener('touchstart', () => {}, { passive: true });
}

/** Call `onForm(form)` when the shell says which form this panel is laid out for. */
export function listenForForm(onForm) {
    showPresses();
    window.addEventListener('message', (event) => {
        const data = event.data;
        if (data && data.type === SHELL_UI.form && typeof data.form === 'string') onForm(data.form);
    });
}
