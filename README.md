# Forest City Live

A browser TV guide. GitHub Pages hosts the page, and a GitHub Action rebuilds the channel lists and TV guide every 3 hours, and again whenever you change `config.json`.

## Edit your channels the easy way

1. Open `https://YOUR-USERNAME.github.io/forestcitylive/#manage` on a computer, and bookmark it.
2. Tap **Test channels in view**. Each channel gets marked **Works** or **Dead**, at about 2 to 3 minutes per 100 channels. Leave the tab open while it runs.
3. Tap **Hide all dead**, then hide anything else you don't want.
4. Add your own categories with **Add category**, then use **Move to…** on each channel.
5. Pick a category in the left rail and tap **Hide category** to remove whole categories.
6. Tap **Copy settings**, open `config.json` on GitHub, tap the pencil, replace everything with what you copied, and **Commit changes**. The site updates in about 2 minutes.

Your edits are saved in that browser until you paste them into GitHub, so you can stop and come back.

## config.json, by hand

- `playlists`: each has a `key` (short, no spaces), a `name` (shown in the menu), an `m3u` source and an `epg` list. Sources can be web addresses or files you upload to a `my` folder in this repository, such as `"my/my-channels.m3u"`. `"auto"` in `epg` means "use the guide named in the playlist".
- `default_playlist`: the `key` that opens first.
- `hide_channels`: channel names exactly as they appear on the page.
- `hide_categories`: categories to remove from the rail.
- `hide_channels_in_hidden_categories`: `true` also hides the channels in those categories, unless you moved them into one of your own.
- `rename_categories`: for example `"General": "Local stations"`.
- `my_categories`: your own categories, each with a list of channel names. They show at the top of the rail.
- `move_into_my_categories`: `true` takes a channel out of its old categories when you move it into one of yours.
- `hide_http_channels`: leave this `true`. Browsers can't play those channels on a secure site.
- `guide_hours` and `guide_descriptions`: lower the hours or set descriptions to `false` if the guide loads slowly.

JSON is strict: use double quotes, put commas between items, and no comma after the last one. If the site stops loading after an edit, undo it in the file's History.
