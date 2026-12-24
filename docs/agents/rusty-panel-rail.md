# Rusty Panel Rail

The rail selects a PowerTools panel in `panel-body` and hides or shows its parent panel. Its `part: "sidebar"` form draws the horizontal shortcuts, while `part: "search"` opens the Herdr picker. It contains no Git, search, file or issue logic; those remain in their PowerTools modules. The active Rusty PowerTools layout mounts the vertical rail inside its right panel card. `tabs-names` keeps the Editor button in the toolbar and shows a **Show right panel** button there when the panel is hidden.

The layout gives supported panel mods `{ bare: true }` directly. The card owns the frame, radius and shadow; there is no `sheet` marker between the card and `panel-body`. Stateful panels copy their previous default-props localStorage into the new bare-props scope once.

`main.js` draws the vertical panel buttons, horizontal shortcuts and picker button. `mod.json` installs the rail without opening it in a panel of its own.

Try it in the Rusty PowerTools layout: click Files, Git, Search, Database and Issues and confirm each matching panel opens. Hide the panel from the rail, then reopen it with **Show right panel** in the topbar.
