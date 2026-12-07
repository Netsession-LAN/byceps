# BYCEPS – Netsession fork

This is a fork of [BYCEPS](https://github.com/byceps/byceps), the
Bring-Your-Computer Event Processing System. The original README is
[`README.rst`](../README.rst).

The default branch `netsession` is exactly upstream BYCEPS plus the feature
branches listed below, merged in this order – nothing else. Each feature
branch is based on upstream and can be merged onto it on its own; a branch
that needs another one is built on top of it and brings it along.

| Branch | What it adds | Built on |
|---|---|---|
| `turnstile` | Optional Cloudflare Turnstile protection for public forms (login, registration, password reset, e-mail confirmation) | upstream |
| `steam` | Connect a Steam account in the user settings (OpenID) | upstream |
| `origin-check` | Refuse writing requests from other sites in the site and admin apps | upstream |
| `upload-limit` | Configurable upload limit; too large uploads get a readable message | upstream |
| `avatar-errors` | Unusable avatar images go back to the form with a message | upstream |
| `metric-collectors` | Extensions can contribute metrics | upstream |
| `tournament` | Tournament system: brackets, groups, free-for-all stages, registration, check-in, results (site, admin, API) | `metric-collectors` |
| `tournament-notifications` | Discord and browser push notifications for the tournament system | `tournament` |
| `profile-accounts` | Show connected external accounts on the user profile | `steam` |
| `fork-ci` | Tests and code ratings for this fork (this README, workflows, qlty, Scrutinizer) | upstream |

## Checks

The workflow [`feature-branches.yml`](workflows/feature-branches.yml) runs
on every push to `netsession` and daily:

- every feature branch on its own: based on upstream, formatting of the
  changed Python files, all tests;
- `netsession` itself: contains every feature branch, the stacked branches
  build on theirs, no commit from anywhere else, merge commits only
  resolve their conflicts.

[`netsession-tests.yml`](workflows/netsession-tests.yml) runs the tests of
`netsession` with coverage for qlty.sh and Scrutinizer.
