// Gray out tiled-VAE settings while the toggle is off.
//
// The four size/overlap dials stay on the node (so saved values survive)
// but they must not look editable when tiled_vae is off. widget.disabled
// is what both LiteGraph canvas widgets and Vue node widgets honour.

import { app } from "../../scripts/app.js";

const NODES = new Set([
    "H3MultishotMemorySampler",
    "H3MultishotSampler",
    "H3InfiniteTakeSampler",
]);

const TOGGLE = "tiled_vae";
const SETTINGS = [
    "vae_tile_size",
    "vae_tile_overlap",
    "vae_temporal_size",
    "vae_temporal_overlap",
];

function isOn(value) {
    return value === true || value === 1 || value === "true";
}

function setDisabled(widget, disabled) {
    if (!widget) return;
    widget.disabled = disabled;
    widget.computedDisabled = disabled;
    if (widget.options) widget.options.disabled = disabled;
    const el = widget.inputEl || widget.element;
    if (el) {
        el.disabled = disabled;
        el.readOnly = disabled;
        el.style.opacity = disabled ? "0.45" : "";
        el.style.pointerEvents = disabled ? "none" : "";
    }
}

function applyTiledVaeEnabled(node, enabled) {
    const on = isOn(enabled);
    for (const w of node.widgets ?? []) {
        if (SETTINGS.includes(w.name)) setDisabled(w, !on);
    }
    node.setDirtyCanvas?.(true, true);
}

function wireToggle(node) {
    const toggle = node.widgets?.find((w) => w.name === TOGGLE);
    if (!toggle || toggle._h3TiledVaeWired) return;
    toggle._h3TiledVaeWired = true;
    const prev = toggle.callback;
    toggle.callback = function (value) {
        const r = prev?.apply(this, arguments);
        applyTiledVaeEnabled(node, value);
        return r;
    };
    const prevChanged = node.onWidgetChanged;
    node.onWidgetChanged = function (name, value) {
        const r = prevChanged?.apply(this, arguments);
        if (name === TOGGLE) applyTiledVaeEnabled(this, value);
        return r;
    };
    applyTiledVaeEnabled(node, toggle.value);
}

app.registerExtension({
    name: "h3.tiledVaeWidgets",

    nodeCreated(node) {
        if (NODES.has(node.comfyClass)) wireToggle(node);
    },

    beforeRegisterNodeDef(nodeType, nodeData) {
        if (!NODES.has(nodeData?.name)) return;
        const origConfigure = nodeType.prototype.onConfigure;
        nodeType.prototype.onConfigure = function (o) {
            origConfigure?.apply(this, arguments);
            wireToggle(this);
            const toggle = this.widgets?.find((w) => w.name === TOGGLE);
            if (toggle) applyTiledVaeEnabled(this, toggle.value);
        };
    },
});
