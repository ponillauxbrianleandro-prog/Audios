# Albion Online cat (Swiftclaw mount family): sources for round 6

Only URLs are stored here (third-party images live in the git-ignored `refs/albion/`). Official sites answered 403 to automated requests and were **not** worked around.

- Owner's image (calico Swiftclaw-type mount + rider): `refs/albion/albion_cat.jpg` (supplied by the owner).
- altchar.com, article on the Shadowcat Swiftclaw skin (blue-grey tiger-striped cat, crouching three-quarter view; the only extra image that helped for mass/fur layout): `https://altchar.com/` (search "Shadowcat Swiftclaw"; images served from `media.altchar.com`).
- mmogah.com, Albion mounts overview (listing of Swiftclaw skins: Shadowcat, Snow Leopard, Amethyst Cougar, Mistprowler, Arena Champion).
- devtrackers.gg, ranger bundle post (image host answered 403: no image obtained).
- Blocked / not obtained (never evaded): `albiondatabase.com` (403), `albiononline.com` (403), `gta.fandom.com`, ArtStation.
- Gameplay video: `tools/video_watch.py fetch` for YouTube clip `TmrjpgKzTU0` returned "Sign in to confirm you're not a bot". The bot check is never evaded: **a `cookies.txt` or a clip supplied by the owner is needed** to measure the real fur animation. Without it, `engine/albion_motion.json` carries standard secondary-animation values and says so.
