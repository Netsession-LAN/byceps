# BYCEPS with tournaments – the Netsession fork

[![Tests][badge-tests]][tests]
[![Documentation][badge-docs]][docs]
[![Scrutinizer coverage][badge-scrutinizer-coverage]][scrutinizer]
[![Scrutinizer quality score][badge-scrutinizer-quality]][scrutinizer]
[![qlty maintainability][badge-qlty-maintainability]][qlty]

> **Thank you, Jochen Kupperschmidt and all contributors of BYCEPS!**
> This repository is a fork of [BYCEPS][upstream], not the original.
> Everything here is built on your work; this fork only adds the
> features described below. The original lives at
> [github.com/byceps/byceps][upstream], its documentation at
> [byceps.readthedocs.io][upstream-docs].

Saturday evening at the LAN party. Sixty players want to know who they
play next, two teams are arguing about a result, and the bracket on the
whiteboard is out of date again. The organizer who should sort it out
is busy fixing a switch.

This fork lets the party website do that job. It adds a complete
tournament system to [BYCEPS][upstream], the Bring-Your-Computer Event
Processing System: players register with the account and ticket they
already have, report their own results, and always see the current
bracket. The organizers only step in when two sides disagree.

![The bracket of a double elimination tournament on the party site][img-bracket]

Under the hood this is BYCEPS as its author publishes it, plus a
handful of additions that each live in a branch of their own. The
additions follow the conventions of BYCEPS (Python, Flask, PostgreSQL,
the same service and blueprint layout, the same tests and tools), they
are switched on in the same configuration file, and every one of them
can be used without the others. Everything is documented: the
documentation of this fork is the [original BYCEPS
documentation][upstream-docs] plus a "Features" section with one page
per addition.

**[Read the documentation][docs]**

## What you get

### Tournament system

Run the tournaments of your party where your attendees already are.

- **For players:** register alone or as a team with an invite code,
  check in, see brackets, groups, the timetable and your open matches,
  report results and chat with your opponent and the admins on the
  match page.
- **For organizers:** create a tournament with a wizard, let the stage
  builder plan a preliminary round and a main stage, generate matches
  with seeding and a timetable, and deal with the few matches that need
  a decision.
- **Formats:** single and double elimination (with optional second
  grand final), round robin groups, league, Swiss, and free-for-all
  formats.
- **For your stream and screens:** a JSON API with brackets, results
  and standings, and metrics for Prometheus.

| Players report, opponents confirm | Groups with live standings |
|---|---|
| ![A match page with the reported result and the chat][img-match] | ![A group stage with matches and standings][img-groups] |

| The organizer's view | Team registration with an invite code |
|---|---|
| ![The matches of a tournament in the admin application][img-admin-matches] | ![The page of a team as its captain sees it][img-team] |

[Tournament system in the documentation][docs-tournament]

### Tournament notifications

"Your match is ready" as a push notification on the player's phone or
as a direct message on Discord, and a thread per tournament in your
Discord forum where results appear on their own. Players choose
whether they want browser notifications, Discord messages or both.

![The notification settings of a party][img-notifications]

[Tournament notifications in the documentation][docs-notifications]

### Steam accounts

Players connect their Steam account by signing in through Steam, like
they can connect Discord. The connected accounts are shown on the user
profile, with a link to the Steam profile, so that team mates and
opponents find each other.

| In the user settings | On the profile |
|---|---|
| ![The connected accounts in the user settings][img-steam] | ![The accounts on a user profile][img-profile] |

[Steam accounts][docs-steam] and
[accounts on the profile][docs-profile] in the documentation

### Protection against bots

Optional [Cloudflare Turnstile][docs-turnstile] on the public forms
(login, registration, password reset, confirmation email), and a
[check that refuses writing requests from other sites][docs-origin].

![The login form with the Turnstile widget][img-turnstile]

### Friendlier uploads

An upload that is too large or not a usable image no longer ends on a
bare error page. The user is back on the form and reads what is wrong.
The [size limit][docs-upload] can be configured, and the
[avatar upload][docs-avatar] names the allowed image types.

![The upload form with the message that names the size limit][img-upload]

### Metrics from additions

Code that adds to BYCEPS can [contribute its own metrics][docs-metrics]
to the Prometheus endpoint. The tournament system uses this.

## Quick start

You need Docker with Docker Compose.

```console
$ git clone https://github.com/Netsession-LAN/byceps.git
$ cd byceps
$ cp docker/byceps/config.toml.example docker/byceps/config.toml
```

In `docker/byceps/config.toml`, set a `secret_key` and turn on the
tournament system by removing the `#` in front of the last two lines
and setting the value to `true`:

```toml
[tournament]
enabled = true
```

Then create the database and the first user, and start everything:

```console
$ docker compose run --rm byceps-apps uv run byceps initialize-database
$ docker compose run --rm byceps-apps uv run byceps create-superuser
$ docker compose --profile tournament up -d
```

Open http://admin.byceps.example:8080/ for the admin application and
http://cozylan.example:8080/ for the demo party site.

The [Docker installation guide][docs-docker] has the details: how to
generate the secret key, the entries for your `hosts` file, and what to
do about logging in without HTTPS on a test machine. Without
`--profile tournament`, BYCEPS starts without the workers of the
tournament system.

## Branches

The default branch `netsession` is the original BYCEPS plus the
branches below, merged in this order, and nothing else.

Every branch is based on the original and **can be merged onto it on
its own**. A branch that needs another one is built on top of it and
brings it along. Each branch contains the code of its feature, the
tests and the documentation.

| Branch | What it adds | Built on |
|---|---|---|
| `turnstile` | Cloudflare Turnstile protection for the public forms | the original |
| `steam` | Connect a Steam account in the user settings | the original |
| `origin-check` | Refuse writing requests from other sites | the original |
| `upload-limit` | Configurable upload size limit with a readable message | the original |
| `avatar-errors` | Unusable avatar images lead back to the form with a message | the original |
| `shop-purchase-approval` | Shop products that may only be bought after the organizer approved a request | the original |
| `shop-ticket-on-order` | Optionally issue tickets when the order is placed instead of when it is paid | the original |
| `metric-collectors` | Additions can contribute metrics | the original |
| `tournament` | The tournament system (site, admin, API) | `metric-collectors` |
| `tournament-notifications` | Browser and Discord notifications for tournaments | `tournament` |
| `tournament-knockout-preliminary` | A knockout preliminary round in the stage builder | `tournament` |
| `tournament-divisions` | Divisions of a tournament with their own limit, start and check-in | `tournament` |
| `tournament-qualifier-finals` | Draw the main round from several qualifier stages automatically | `tournament` |
| `tournament-ticket-entries` | Participants from tickets instead of a registration | `tournament-divisions` |
| `tournament-best-of` | Best-of series: the number of games of a match, shown and checked | `tournament` |
| `profile-accounts` | Connected accounts on the user profile | `steam` |
| `fork-ci` | What only this fork needs: this README, the checks and the documentation build | the original |

## How it is checked

[`feature-branches.yml`](workflows/feature-branches.yml) runs on every
push to `netsession` and once a day:

- **every branch on its own:** it is based on the original, its Python
  files are formatted, its new Python files carry their author's
  copyright line, its German catalog lists exactly the texts of the code
  and translates all of them, and all tests pass;
- **`netsession` itself:** it contains every branch, the stacked
  branches build on theirs, it has no commit from anywhere else, and
  merge commits only resolve their conflicts.

[`netsession-tests.yml`](workflows/netsession-tests.yml) runs the tests
of `netsession` with coverage.

The documentation is built by Read the Docs from `netsession`. A
warning, such as a broken cross-reference, fails the build.

## Credits

BYCEPS is the work of Jochen Kupperschmidt and its contributors.
Thank you for building it and for publishing it as free software. This
fork only adds the features described above; everything else is
theirs.

- The original: [github.com/byceps/byceps][upstream]
- The official documentation: [byceps.readthedocs.io][upstream-docs]

## License

BYCEPS is licensed under the [BSD 3-Clause "New" or "Revised"
License](../LICENSE). The original README is
[`README.rst`](../README.rst).

[upstream]: https://github.com/byceps/byceps
[upstream-docs]: https://byceps.readthedocs.io/
[tests]: https://github.com/Netsession-LAN/byceps/actions/workflows/netsession-tests.yml
[badge-tests]: https://github.com/Netsession-LAN/byceps/actions/workflows/netsession-tests.yml/badge.svg?branch=netsession
[badge-docs]: https://readthedocs.org/projects/netsession-byceps/badge/?version=latest
[scrutinizer]: https://scrutinizer-ci.com/g/Netsession-LAN/byceps/?branch=netsession
[badge-scrutinizer-coverage]: https://scrutinizer-ci.com/g/Netsession-LAN/byceps/badges/coverage.png?b=netsession
[badge-scrutinizer-quality]: https://scrutinizer-ci.com/g/Netsession-LAN/byceps/badges/quality-score.png?b=netsession
[qlty]: https://qlty.sh/gh/Netsession-LAN/projects/byceps
[badge-qlty-maintainability]: https://qlty.sh/gh/Netsession-LAN/projects/byceps/maintainability.svg

[docs]: https://netsession-byceps.readthedocs.io/en/latest/
[docs-docker]: https://netsession-byceps.readthedocs.io/en/latest/installation_docker/index.html
[docs-tournament]: https://netsession-byceps.readthedocs.io/en/latest/features/tournament.html
[docs-notifications]: https://netsession-byceps.readthedocs.io/en/latest/features/tournament/notifications.html
[docs-steam]: https://netsession-byceps.readthedocs.io/en/latest/features/steam.html
[docs-profile]: https://netsession-byceps.readthedocs.io/en/latest/features/external_accounts_on_profile.html
[docs-turnstile]: https://netsession-byceps.readthedocs.io/en/latest/features/turnstile.html
[docs-origin]: https://netsession-byceps.readthedocs.io/en/latest/features/cross_site_request_check.html
[docs-upload]: https://netsession-byceps.readthedocs.io/en/latest/features/upload_size_limit.html
[docs-avatar]: https://netsession-byceps.readthedocs.io/en/latest/features/avatar_upload_errors.html
[docs-metrics]: https://netsession-byceps.readthedocs.io/en/latest/features/metric_collectors.html

[img-bracket]: https://raw.githubusercontent.com/Netsession-LAN/byceps/netsession/docs/features/tournament/site_bracket.png
[img-match]: https://raw.githubusercontent.com/Netsession-LAN/byceps/netsession/docs/features/tournament/site_match.png
[img-groups]: https://raw.githubusercontent.com/Netsession-LAN/byceps/netsession/docs/features/tournament/site_groups.png
[img-admin-matches]: https://raw.githubusercontent.com/Netsession-LAN/byceps/netsession/docs/features/tournament/admin_matches.png
[img-team]: https://raw.githubusercontent.com/Netsession-LAN/byceps/netsession/docs/features/tournament/site_team.png
[img-notifications]: https://raw.githubusercontent.com/Netsession-LAN/byceps/netsession/docs/features/tournament/notifications_admin_party.png
[img-steam]: https://raw.githubusercontent.com/Netsession-LAN/byceps/netsession/docs/features/steam_settings.png
[img-profile]: https://raw.githubusercontent.com/Netsession-LAN/byceps/netsession/docs/features/external_accounts_on_profile.png
[img-turnstile]: https://raw.githubusercontent.com/Netsession-LAN/byceps/netsession/docs/features/turnstile_login.png
[img-upload]: https://raw.githubusercontent.com/Netsession-LAN/byceps/netsession/docs/features/upload_size_limit.png
