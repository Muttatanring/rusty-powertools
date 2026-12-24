# Rusty Panel Rail

The rail selects a PowerTools panel in `panel-body` and hides or shows its parent panel. Its `part: "sidebar"` form draws the horizontal shortcuts, while `part: "search"` opens the Herdr picker. It contains no Git, search, file or issue logic; those remain in their PowerTools modules. The active Rusty PowerTools layout mounts the vertical rail inside its right panel card. Its `tabs-names` toolbar keeps only the Editor button there, avoiding duplicate panel buttons. A transparent `sheet` marker wraps the panel stack so each PowerTools panel draws bare inside the card; this preserves the mods' existing localStorage keys while the card owns its frame, radius and shadow.

`main.js` draws the vertical panel buttons, horizontal shortcuts and picker button. `mod.json` installs the rail without opening it in a panel of its own.

Try it in the Rusty PowerTools layout: click Files, Git, Search, Database and Issues and confirm each matching panel opens. Click the bottom button to hide the panel; show the panel again from the tab toolbar.
