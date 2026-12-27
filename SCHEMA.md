# Schema

Two stores, plus records imported from Liquipedia. The site's facts live in JSON files in this repo;
what members add lives in a Supabase Postgres database. Neither copies the other.

## `site/data/*.json` (owner: this repo)

Read by the page (`site/assets/app.js`) and written by hand, by `bot/update.py` and by
`tools/timeless_people.py`. `bot/validate.py` checks them in every workflow.

| File | Holds |
| --- | --- |
| `lore.json`, `esports.json`, `t2.json` | Eras and timeline items, with VODs, viewership and community summaries |
| `teams.json` | Every team: badge, region, tier, titles, X handle |
| `alumni.json` | Every person who was at Timeless: `id`, role, stints, placements, public handles. The roster's owner |
| `social.json` | Notable posts |
| `metrics.json` | Viewership and player counts |
| `triumvirate.json` | The three founders' chapters |
| `site.json` | Owner link, donation link, and `backend`: the Supabase project's address and public key |
| `meta.json` | When the data last changed |

## Members database (owner: `supabase/migrations/`)

Applied with `supabase db push`. Only the page reads it, through Supabase's API, and every table has
row-level security. No other app reads these tables.

| Table | Columns | Used for | Who can read | Who can write |
| --- | --- | --- | --- | --- |
| `member` | `user_id` → `auth.users`, `roster_id` (an `id` in `alumni.json`), `owner`, `created_at` | Ties an invited account to one roster entry | Members | The project owner, through `add_member()` in the SQL editor |
| `profile` | `roster_id`, `bio` (≤ 1200), `hidden`, `updated_at` | What a member adds to their own spotlight, or their choice to hide it | The member whose `roster_id` it is | That member |
| `profile_public` (view) | `roster_id`, `hidden`, `bio` (empty when hidden), `updated_at` | What the page shows of every profile | Everyone | Nobody |
| `thread` | `id`, `created_at` | A conversation | Its members | `start_thread()` only |
| `thread_member` | `thread_id`, `user_id` | Who is in a conversation | Its members | `start_thread()` only |
| `message` | `id`, `thread_id`, `sender`, `body` (1–4000), `sent_at` | What members write to each other | The conversation's members | A member of the conversation, as themselves, unless either side has blocked the other |
| `block` | `blocker`, `blocked` | A member refusing messages from another | The blocker | The blocker |
| `report` | `id`, `message_id`, `reporter`, `reason`, `created_at` | A message flagged for the owners | Members with `owner` | A member who can read that message |

Facts the database does not hold: names, roles, handles and stints stay in `alumni.json`. `profile.hidden`
keeps a person off the page; taking them out of `alumni.json` is still a change to this repo.

Email addresses live only in Supabase's own `auth.users`. No table here copies them.

## `bot/out/liquipedia/*.json` (owner: Liquipedia)

Liquipedia owns these facts. The importer reads them through Liquipedia's API and
writes its output to `bot/out/liquipedia/`, which is not committed. Each record
carries the link to the Liquipedia page it came from. Liquipedia's text is licensed
[CC-BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/), so files built from
it carry that licence and the site credits Liquipedia as the source.

To correct an imported fact, correct it on Liquipedia and re-run the importer. Do not
edit the imported value here.

### Team record (`bot/out/liquipedia/teams.json`)

| Field | Meaning |
|---|---|
| `id` | Liquipedia page title in lower case, with spaces and slashes as underscores |
| `name` | Team name from its infobox |
| `liquipedia` | Link to the team's Liquipedia page |
| `region` | Region, in one spelling per region; a region the importer has no spelling for is kept as Liquipedia writes it |
| `location` | Country |
| `created` | Date the team was formed, `YYYY-MM-DD`, or just the year or month where Liquipedia knows no more |
| `disbanded` | Date it disbanded, in the same form; absent while active |
| `links[]` | Social and web links: `label` (`X`, `Twitch`, `YouTube`, `Instagram`, `Facebook`, `Discord`, `TikTok`, `Website`) and `url` |

### Competition record (`bot/out/liquipedia/competitions.json`)

| Field | Meaning |
|---|---|
| `id` | Liquipedia page title in lower case, with spaces and slashes as underscores |
| `name` | Tournament name from its infobox |
| `liquipedia` | Link to the tournament's Liquipedia page |
| `series` | The series it belongs to, such as Overwatch Contenders |
| `tier` | Liquipedia's tier number: 1 is S-tier, 2 is A-tier, down to 5 for D-tier. Absent where Liquipedia files the event as miscellaneous |
| `tierType` | Liquipedia's tier type where it sets one, such as Qualifier |
| `start`, `end` | Dates, `YYYY-MM-DD`; the same day for a one-day event |
| `type` | `Online` or `Offline` |
| `country`, `city` | Where it was held, or the region for online play |
| `prizeUsd` | Prize pool in US dollars, rounded to a whole dollar |
| `teams` | Number of teams |
| `links[]` | As for a team |

Winners and placements are not imported. Liquipedia's page source does not hold them
in a readable form: older pages name teams by template shortcut, newer pages fill
placements in from the bracket when the page is drawn.

### Planned, not yet built

Merging these records into the files the page reads: `teams.json` gains a `links[]`
field and a `liquipedia` field beside the existing `x`, and a new `competitions.json`
appears in `site/data/`.
