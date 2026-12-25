// Back and forward buttons, like Slack's: every space and tab you look at goes into a history,
// and the arrows step through it. A step is a tab; clicking around panes inside a tab, or
// opening another side panel, only updates what that step comes back to (history.js).
// The history is kept in localStorage, so it survives restarts, layout switches and reloads.

import { View, div, svg } from "gpui-kit";
import { h_flex, v_flex } from "gpui-base";
import { checking, closeOverlay, focused, layout, nextCommand, openOverlay, panes, props, run, shared, spaces, theme } from "herdr";
import * as alias from "./alias.js";
import * as H from "./history.js";

const ROW_HEIGHT = 28;
const STORE = "history";

function find(node, id) {
  if (node?.id === id) return node;
  for (const child of node?.children ?? []) {
    const found = find(child, id);
    if (found) return found;
  }
  return null;
}

// The side panel shown now: its child's id, null when closed, undefined in a layout without one.
function panelNow() {
  const root = layout(), panel = find(root, "panel"), body = find(panel, "panel-body");
  if (!panel || !body) return undefined;
  return panel.hidden ? null : body.active ?? null;
}

function selectPanel(want) {
  const root = layout(), panel = find(root, "panel"), body = find(panel, "panel-body");
  if (!panel || !body) return;
  if (want === null) {
    if (!panel.hidden) run("layout.hide", { id: "panel" });
  }
  else if (typeof want === "string" && find(body, want)) {
    if (body.active !== want) run("layout.select", { stack: "panel-body", child: want });
    if (panel.hidden) run("layout.show", { id: "panel" });
  }
}

export default class BackForward extends View {
  init(_p, cx) {
    const p = props();
    if (p?.overlay && Array.isArray(p.recent)) {
      this.menu = p;
      return;
    }
    this.history = checking() ? H.create() : H.load(localStorage.getItem(STORE));
    if (!checking()) cx.spawn(async (cx) => {
      for (;;) {
        const command = await nextCommand();
        if (command === "back" || command === "forward") this.go(command === "back" ? -1 : 1, cx);
        cx.notify();
      }
    });
  }

  keep() {
    if (!checking()) localStorage.setItem(STORE, H.save(this.history));
  }

  go(direction, cx) {
    // A copy of the destination: renders between these commands may already change the step.
    const target = H.start(this.history, direction, spaces(), Date.now());
    if (!target) return;
    const { space, tab, pane, panel } = target;
    const switching = focused()?.space !== space;
    const panels = shared("rusty.spacePanels");
    const hasSavedPanel = switching && panels && typeof panels === "object" && !Array.isArray(panels) && space in panels;
    const want = hasSavedPanel ? panels[space] : panel;
    if (typeof want === "string") selectPanel(want);
    if (switching) run("space.select", { id: space });
    run("tab.select", { id: tab });
    if (pane && panes().some((p) => p.tab === tab && p.pane === pane)) run("pane.focus", { pane });
    if (want === null) selectPanel(null);
  }

  mouseHistory(e, cx) {
    const m = e.modifiers;
    if (!m.alt || m.shift || m.control || m.platform || m.function) return;
    if (e.button !== "back" && e.button !== "forward") return;
    cx.stop_propagation();
    this.go(e.button === "back" ? -1 : 1, cx);
  }

  recentMenu(t, available) {
    const byId = new Map(available.map((space) => [space.id, space]));
    const recent = this.menu.recent.map((id) => byId.get(id)).filter(Boolean);
    const hidden = shared("names.hidden");
    const row = (space) => {
      const name = hidden ? alias.project(space.name) : space.name;
      const machine = hidden ? alias.machine(space.machine) : space.machine;
      return h_flex().id(`recent-${space.id}`).h(ROW_HEIGHT).flex_none().items_center().gap(7).px(7).rounded(5)
        .cursor_pointer().hover((s) => s.bg(t.hover))
        .tooltip(machine ? `${name} · ${machine}` : name)
        .on_click(() => {
          closeOverlay(this.menu.overlay);
          if (spaces().some((s) => s.id === space.id && !s.active)) {
            const panels = shared("rusty.spacePanels");
            const want = panels && typeof panels === "object" && !Array.isArray(panels) && space.id in panels ? panels[space.id] : null;
            if (typeof want === "string") selectPanel(want);
            run("space.select", { id: space.id });
            if (want === null) selectPanel(null);
          }
        })
        .child(div().size(14).flex_none().when(space.active, (el) =>
          el.child(svg("mods/workspace-chrome/check.svg").size(14).text_color(t.accent))))
        .child(div().flex_1().min_w(0).truncate().child(name))
        .when(Boolean(machine), (el) => el.child(div().max_w(100).truncate().text_size(11).text_color(t.muted).child(machine)));
    };
    return v_flex().w_full().min_h(0).p(5).bg(t.popover).text_size(13).text_color(t.foreground)
      .child(div().px(7).py(4).flex_none().text_size(11).font_semibold().text_color(t.muted).child("Recent workspaces"))
      .child(recent.length
        ? v_flex().id("recent-list").min_h(0).h(ROW_HEIGHT * Math.min(10, recent.length)).overflow_y_scrollbar().children(recent.map(row))
        : div().px(7).py(6).text_color(t.muted).child("No recent workspaces"));
  }

  button(t, id, icon, direction, label, available) {
    const enabled = H.nextIndex(this.history, direction, available) !== null;
    return div().id(id).size(28).flex_none().flex().items_center().justify_center().rounded(7)
      .text_color(enabled ? t.foreground : t.dim).opacity(enabled ? 1 : 0.45)
      .when(enabled, (el) => el.cursor_pointer().hover((s) => s.bg(t.hover)))
      .tooltip(`${label} · Right-click for recent workspaces`)
      .on_mouse_down("right", (e, cx) => {
        cx.stop_propagation();
        openOverlay({ mod: "back-and-forward", kind: "popup", at: e.position, width: 260, props: { recent: this.history.recent } });
      })
      .on_mouse_down("left", (_e, cx) => cx.stop_propagation())
      .on_click((_e, cx) => this.go(direction, cx))
      .child(svg(`mods/workspace-chrome/${icon}.svg`).size(18));
  }

  render() {
    const t = theme(), available = spaces();
    if (this.menu) return this.recentMenu(t, available);
    // Render runs on every focus and layout change, so this is where the history follows along.
    if (H.follow(this.history, focused(), panelNow(), Date.now())) this.keep();
    // Outside the status block, capture the press before the editor or diff gets it.
    // Inside, the same gesture goes through the block's own button handlers.
    const press = (e, cx) => this.mouseHistory(e, cx);
    return h_flex().size_full().bg(t.chrome).px(6).gap(2).items_center()
      .on_mouse_down_out(press)
      .on_mouse_down("back", press)
      .on_mouse_down("forward", press)
      .child(this.button(t, "back", "chevron-left", -1, "Back", available))
      .child(this.button(t, "forward", "chevron-right", 1, "Forward", available));
  }
}
