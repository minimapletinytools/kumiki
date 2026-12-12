/**
 * The prompt-here button in the viewer (prompt-here.js): where the selection is on screen, what a place
 * would cover, and what the agent is told is selected.
 *
 * A mixin of the viewer (viewer-app.js): its methods run as the viewer's.
 */

import { BUTTON_SIZE, PromptHere, extentsOf, placeButton } from './prompt-here.js';
import { ViewerPhase, t, vscode } from './viewer-shared.js';

// More members than this are placed by their boxes rather than every vertex.
const EXACT_MEMBERS = 12;
// How long the view must be still before a corner that no longer suits is given up for another.
const SETTLE_MS = 250;

export const PromptHereMixin = (Base) => class extends Base {
    setPromptHereEnabled(enabled) {
        this.displayOptions.set('promptHere', Boolean(enabled));
        this.requestUpdate();
    }

    /** Whether the button is offered: a prompt would go somewhere, and the option is on. */
    get offersPromptHere() {
        return this.panelFlags.promptsOffered && this.promptHere;
    }

    /** Note where the pointer went down in the page: the next selection is taken to come from there. */
    notePromptHereClick(event) {
        this._promptHereClicked = { x: event.clientX, y: event.clientY };
    }

    /** Put the button where it goes, or away. Every frame. */
    updatePromptHere() {
        const offered = this.offersPromptHere && this.selectionManager.hasSelection() && !this.layoutEditing
            && !this.measureDraft.isActive && !this.stlEditor && this.viewState.phase === ViewerPhase.READY;
        if (!this._promptHere) {
            if (!offered) return;
            this._promptHere = new PromptHere(this.renderRoot.querySelector('#viewport'), {
                t,
                about: () => this._promptHereAbout(),
                send: ({ text, selection, label }) => vscode && vscode.postMessage({ type: 'promptAgent', text, selection, label }),
                copy: ({ text, selection }) => vscode && vscode.postMessage({ type: 'copyAgentPrompt', text, selection }),
            });
        }
        const selected = offered ? this._promptHereSelection() : null;
        if (selected !== this._promptHereSelected) {
            this._promptHereSelected = selected;
            this._promptHereFrom = this._promptHereClicked || null;
            this._promptHereCorner = null;
            this._promptHereSeen = null;
            this._promptHere.selectionChanged();
        }
        if (!selected) {
            this._promptHere.showAt(null);
            return;
        }
        const element = this._promptHere.view;
        const view = { width: element.offsetWidth, height: element.offsetHeight };
        const viewport = this._promptHereViewport();
        const seen = this._promptHereSeenNow(viewport, view);
        const now = performance.now();
        const moved = seen !== this._promptHereSeen;
        if (moved) {
            this._promptHereSeen = seen;
            this._promptHereMovedAt = now;
            this._promptHereSettled = false;
            this._promptHereExtents = this._selectionExtents(viewport, view);
        }
        if (!this._promptHereExtents) {
            // What is lit may not be drawn yet: looked for again next frame.
            this._promptHereSeen = null;
            this._promptHere.showAt(null);
            return;
        }
        const settles = !this._promptHereSettled && now - this._promptHereMovedAt > SETTLE_MS;
        if (!moved && !settles) return;
        if (settles) this._promptHereSettled = true;
        // While the view moves the button stays at its corner; once still, it goes wherever is best.
        const keep = this._promptHereCorner && !settles ? this._promptHereCorner : null;
        const rect = element.getBoundingClientRect();
        const from = this._promptHereFrom;
        const place = placeButton({
            extents: this._promptHereExtents,
            view,
            clicked: from ? { x: from.x - rect.left, y: from.y - rect.top } : { x: view.width / 2, y: view.height / 2 },
            covering: (one) => (keep ? Number(one.corner !== keep) : this._promptHereCovers(one, rect)),
        });
        // Chosen by then: turning the view keeps to this corner.
        if (place) this._promptHereCorner = place.corner;
        if (settles && place) this._promptHereFrom = { x: rect.left + place.cx, y: rect.top + place.cy };
        this._promptHere.showAt(place);
    }

    /** What is selected, as one string that changes when it does, or null. */
    _promptHereSelection() {
        const { focus, selectedTimbers, scope } = this.selectionManager;
        return this.selectionManager.hasSelection()
            ? JSON.stringify([focus && [focus.kind, focus.timberKey, focus.path, focus.featureLabel, focus.viewportId, focus.measureKey],
                [...selectedTimbers], scope])
            : null;
    }

    _promptHereViewport() {
        const id = this.selectionManager.measurementFocus ? this.selectionManager.measurementFocus.viewportId : this.selectionManager.scope;
        return this.viewports.find((one) => one.id === id) || this.activeViewport;
    }

    /** What the selection's place on screen depends on, as one string. */
    _promptHereSeenNow(viewport, view) {
        const page = this.pageScreenRect(view.width, view.height);
        const lit = [...this._highlightObjects.values()].filter((object) => object.userData.role === 'selection');
        const first = this.sceneManager.get([...this.selectionManager.selectedTimbers][0]);
        const label = this.selectionManager.measurementFocus ? this._focusedMeasurementRect() : null;
        return [view.width, view.height, page.x, page.y, page.width, page.height, ...viewport.spec.rect,
            ...viewport.camera.matrixWorldInverse.elements, ...viewport.camera.projectionMatrix.elements,
            ...lit.map((object) => object.uuid), ...(first && first.mesh ? [first.mesh.uuid, ...first.mesh.matrixWorld.elements] : []),
            ...(label ? [label.left, label.top, label.right, label.bottom] : [])].join();
    }

    _focusedMeasurementRect() {
        const group = this.renderRoot.querySelector('#measurement-overlay .dim-focused');
        return group ? group.getBoundingClientRect() : null;
    }

    /** The box the selection takes up in the view, in pixels of it, or null. */
    _selectionExtents(viewport, view) {
        if (this.selectionManager.measurementFocus) {
            const group = this._focusedMeasurementRect();
            const rect = this._promptHere.view.getBoundingClientRect();
            return group && { left: group.left - rect.left, right: group.right - rect.left,
                top: group.top - rect.top, bottom: group.bottom - rect.top };
        }
        const page = this.pageScreenRect(view.width, view.height);
        // Highlights first; a node with none is placed by its timber.
        const lit = this.selectionManager.csgFocus
            ? [...this._highlightObjects.values()].filter((object) => object.userData.role === 'selection') : [];
        const bundles = [...(lit.length ? [] : this._promptHereMemberKeys())].map((key) => this.sceneManager.get(key))
            .filter((bundle) => bundle && bundle.mesh);
        const points = [];
        const add = (x, y, z, matrix) => {
            const at = new THREE.Vector3(x, y, z).applyMatrix4(matrix);
            const on = this._projectToPage([at.x, at.y, at.z], viewport, page);
            if (on.inFront) points.push(on);
        };
        const addAll = (attribute, matrix) => {
            for (let i = 0; i < attribute.count; i++) add(attribute.getX(i), attribute.getY(i), attribute.getZ(i), matrix);
        };
        for (const object of lit) {
            const { position, instanceStart, instanceEnd } = object.geometry.attributes;
            if (instanceStart) {
                addAll(instanceStart, object.matrixWorld);
                addAll(instanceEnd, object.matrixWorld);
            } else {
                addAll(position, object.matrixWorld);
            }
        }
        for (const { mesh } of bundles) {
            if (bundles.length <= EXACT_MEMBERS) {
                addAll(mesh.geometry.attributes.position, mesh.matrixWorld);
                continue;
            }
            if (!mesh.geometry.boundingBox) mesh.geometry.computeBoundingBox();
            const { min, max } = mesh.geometry.boundingBox;
            for (const x of [min.x, max.x]) for (const y of [min.y, max.y]) for (const z of [min.z, max.z]) add(x, y, z, mesh.matrixWorld);
        }
        return extentsOf(points);
    }

    _promptHereMemberKeys() {
        const focus = this.selectionManager.csgFocus;
        return focus ? [focus.timberKey] : this.selectionManager.selectedTimbers;
    }

    /** How much the button at `place` would cover: members count one a point, anything else in the way ten. */
    _promptHereCovers(place, rect) {
        const canvas = this.renderRoot.querySelector('#c');
        const inset = 2;
        let covered = 0;
        for (const [dx, dy] of [[0.5, 0.5], [0, 0], [1, 0], [0, 1], [1, 1]]) {
            const x = rect.left + place.x + inset + dx * (BUTTON_SIZE - 2 * inset);
            const y = rect.top + place.y + inset + dy * (BUTTON_SIZE - 2 * inset);
            const top = document.elementsFromPoint(x, y).find((one) => !this._promptHere.button.contains(one));
            if (top !== canvas) covered += 10;
            else if (this._findMembersAlongRay(x, y).hits.length > 0) covered += 1;
        }
        return covered;
    }

    /** What is selected: a label for the box, and as selection-copy.js's describeSelection takes it. */
    _promptHereAbout() {
        const measurement = this.focusedMeasurement();
        const frameName = (this.currentFrameData || {}).name || null;
        if (measurement) {
            const item = this._measurementForCopy(this.isInDrawing ? measurement.viewportId : null, measurement);
            return { label: item.between, selection: { frameName, item, detailed: true } };
        }
        const focus = this.selectionManager.csgFocus;
        const selection = this.selectionPanel.selectionForCopy();
        const names = this.selectionManager.getSelectedTimbers()
            .map((key) => (this.memberMetadataByKey.get(key) || {}).name || key);
        if (focus) {
            const timberName = (this.memberMetadataByKey.get(focus.timberKey) || {}).name || focus.timberKey;
            const label = [timberName, ...(focus.path || []), focus.featureLabel].filter(Boolean).join(' › ');
            if (focus.featureLabel) return { label, selection };
            const detail = this.lastPickDetail || {};
            return { label, selection: { frameName, detailed: true, item: {
                kind: 'csg', timberName, memberKey: focus.timberKey, path: focus.path || [],
                node: { label: detail.nodeLabel, displayName: detail.nodeDisplayName, kind: detail.nodeKind },
            } } };
        }
        return { label: names.join(', '), selection: { ...selection, more: names.slice(window.KigumiSelectionCopy.MAX_MEMBERS) } };
    }
};
