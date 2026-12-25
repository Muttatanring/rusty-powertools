import { View, div, svg } from "gpui-kit";
import { h_flex, v_flex } from "gpui-base";
import { layout, run, theme, spaces, shared, setShared } from "herdr";

const ITEMS = [
  { child: "files", icon: "folder", label: "Files" },
  { child: "changes", icon: "git-branch", label: "Git" },
  { child: "search", icon: "search", label: "Search" },
  { child: "database", icon: "layers", label: "Database" },
  { child: "issues", icon: "file-text", label: "Issues" },
  { child: "skillshare", icon: "skillshare", label: "Skillshare" },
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
    const body = find(layout(), "panel-body"), active = body?.active;
    const items = ITEMS.filter((item) => {
      const node = find(body, item.child);
      return node && !node.hidden;
    });
    const button = (item) => {
      const on = active === item.child;
      const glyph = svg(`mods/rusty-panel-rail/${item.icon}.svg`).size(17);
      return h_flex().id(`rusty-panel-${item.child}`).w_full().h(40).relative().items_center().justify_center()
        .cursor_pointer().text_color(on ? t.foreground : t.muted).hover((s) => s.text_color(t.foreground))
        .tooltip(item.label)
        .on_click(() => {
          rememberPanel(item.child);
          run("layout.select", { stack: "panel-body", child: item.child });
        })
        .when(on, (el) => el.child(div().absolute().left(0).top(10).bottom(10).w(2).rounded(1).bg(t.accent)))
        .child(h_flex().size(30).items_center().justify_center().rounded(7).when(on, (el) => el.bg(t.selected))
          .child(glyph));
    };

    return v_flex().id("rusty-panel-rail").w(44).flex_none().size_full().py(6).gap(2)
      .border_l_1().border_color(t.border).bg(t.chrome).children(items.map(button))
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
