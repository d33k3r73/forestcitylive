# Forest City Live

A browser TV guide for free public playlists. GitHub Pages hosts the page, and a GitHub Action refreshes the channel lists and TV guide every 3 hours. Both are free.

## Set it up (about 10 minutes)

1. Make a free account at github.com.
2. Click **New repository**. Name it `forestcitylive`, set it to **Public**, and click **Create repository**.
3. On the new repo page, click **uploading an existing file**. Drag in everything from this folder: `index.html`, `README.md`, and the `scripts` and `.github` folders. Click **Commit changes**.
4. Go to **Settings → Pages**. Under "Build and deployment", pick **Deploy from a branch**, then **main** and **/ (root)**, and click **Save**.
5. Go to **Actions**, then **Build TV guide**, then **Run workflow**. It takes a few minutes. After that it runs on its own every 3 hours.
6. Open `https://YOUR-USERNAME.github.io/forestcitylive/` on your phone, tap **QR flyer**, and print it.

## Files

- `index.html`: the whole site.
- `scripts/build_guide.py`: downloads the playlists and guide, then keeps only the next 14 hours for channels in the playlist.
- `.github/workflows/guide.yml`: the schedule that runs the script.
- `data/`: created by the script. Don't edit these files by hand.

## Changing the playlists

Edit `PLAYLISTS` near the top of `scripts/build_guide.py`, and the matching `<option>` lines and `REMOTE` list in `index.html`.
