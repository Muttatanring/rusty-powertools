# Rusty Panel Rail

The rail selects a PowerTools panel in `panel-body` and hides or shows its parent panel. Its `part: "sidebar"` form draws the horizontal shortcuts, while `part: "search"` opens the Herdr picker. It contains no Git, search, file or issue logic; those remain in their PowerTools modules. The active Rusty PowerTools layout uses the `tabs-names` toolbar for panel switching and does not mount this rail, avoiding a second set of panel buttons. The rail remains available to layouts that want a separate panel strip.

`main.js` draws the vertical panel buttons, horizontal shortcuts and picker button. `mod.json` installs the rail without opening it in a panel of its own.

When this rail is mounted in a layout, click Files, Git, Search, Database and Issues and confirm each matching panel opens. Click the bottom button to hide the panel; show the panel again from the layout's panel control.
