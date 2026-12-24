# Rusty Panel Rail

The rail selects a PowerTools panel in `panel-body` and hides or shows its parent panel. Its `part: "sidebar"` form draws the horizontal shortcuts, while `part: "search"` opens the Herdr picker. It contains no Git, search, file or issue logic; those remain in their PowerTools modules.

`main.js` draws the vertical panel buttons, horizontal shortcuts and picker button. `mod.json` installs the rail without opening it in a panel of its own.

Try it in the Rusty PowerTools layout: click Files, Git, Search, Database and Issues and confirm each matching panel opens. Click the bottom button to hide the panel; show the panel again from the window's panel control.
