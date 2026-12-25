import { View, div, svg } from "gpui-kit";
import { h_flex, v_flex } from "gpui-base";
import { layout, props, run, theme, spaces, shared, setShared } from "herdr";

const ITEMS = [
  { child: "files", icon: "folder", label: "Files" },
  { child: "changes", icon: "git-branch", label: "Git" },
  { child: "search", icon: "search", label: "Search" },
  { child: "database", icon: "layers", label: "Database" },
  { child: "issues", icon: "file-text", label: "Issues" },
];

function find(node, id) {
  if (!node || typeof node !== "object") return null;
  if (node.id === id) return node;
  for (const child of node.children ?? []) {
    const found = find(child, id);
    if (found) return found;
  }
  return null;
}

function rememberPanel(value) {
  const id = spaces().find((space) => space.active)?.id;
  if (!id) return;
  const current = shared("rusty.spacePanels");
  const next = current && typeof current === "object" && !Array.isArray(current) ? { ...current } : {};
  next[id] = value;
  setShared("rusty.spacePanels", next);
}

export default class RustyPanelRail extends View {
  render() {
    const t = theme();
    const active = find(layout(), "panel-body")?.active;
    const part = props()?.part;
    if (part === "search") {
      return h_flex().id("rusty-sidebar-search").h(30).flex_none().mx(10).px(9).gap(7).items_center()
        .rounded(7).border_1().border_color(t.border).bg(t.background).cursor_pointer()
        .text_color(t.muted).hover((s) => s.border_color(t.accent).text_color(t.foreground))
        .on_click(() => run("mod.open", { name: "picker" }))
        .child(svg("mods/rusty-panel-rail/search.svg").size(14))
        .child(div().flex_1().text_size(12).child("Search or run…"))
        .child(div().px(4).rounded(4).bg(t.hover).text_size(10).child("Super+⇧P"));
    }
    const horizontal = part === "sidebar";
    const button = (item) => {
      const on = active === item.child;
      return h_flex().id(`rusty-panel-${horizontal ? "sidebar-" : ""}${item.child}`)
        .when(horizontal, (el) => el.size(30))
        .when(!horizontal, (el) => el.w_full().h(40).relative())
        .items_center().justify_center()
        .cursor_pointer().text_color(on ? t.foreground : t.muted).hover((s) => s.text_color(t.foreground))
        .tooltip(item.label)
        .on_click(() => {
          rememberPanel(item.child);
          run("layout.select", { stack: "panel-body", child: item.child });
        })
        .when(on && !horizontal, (el) => el.child(div().absolute().left(0).top(10).bottom(10).w(2).rounded(1).bg(t.accent)))
        .child(h_flex().size(30).items_center().justify_center().rounded(7).when(on, (el) => el.bg(t.selected))
          .child(svg(`mods/rusty-panel-rail/${item.icon}.svg`).size(horizontal ? 16 : 17)));
    };

    if (horizontal) {
      return h_flex().id("rusty-sidebar-panel-shortcuts").h(40).flex_none().px(4).gap(2).items_center()
        .justify_between().rounded(8).bg(t.hover).children(ITEMS.map(button));
    }

    return v_flex().id("rusty-panel-rail").w(44).flex_none().size_full().py(6).gap(2)
      .border_l_1().border_color(t.border).bg(t.chrome).children(ITEMS.map(button))
      .child(div().flex_1())
      .child(h_flex().id("rusty-panel-close").w_full().h(36).items_center().justify_center().cursor_pointer()
        .text_color(t.muted).hover((s) => s.text_color(t.foreground)).tooltip("Hide panel")
        .on_click(() => {
          rememberPanel(null);
          run("layout.hide", { id: "panel" });
        })
        .child(svg("mods/rusty-panel-rail/panel-right.svg").size(16)));
  }
}
