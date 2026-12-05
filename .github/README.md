# MCCodes v2

MCCodes v2 is a browser game engine in PHP, released as open source under the MIT licence. This repository is a maintained copy of the MIT release with full history, plus our fixes and a test harness.

- Licence: MIT ([LICENSE](../LICENSE)), Copyright (c) 2024 Dave Macaulay & MCCodes.
- Written by Dabomstew and ColdBlooded. Published at [`davemacaulay/mccodesv2`](https://github.com/davemacaulay/mccodesv2); our history starts at that MIT release, tagged [`upstream-v2-mit`](https://github.com/LFStudio-x-Blackwave-Studios/mccodes-v2/tree/upstream-v2-mit) (`e911980`), and our fixes are separate commits on top.
- Maintained by LF Studio × Blackwave Studios.

> [!IMPORTANT]
> If you run a game on the original v2 release, update it. The release has known security holes, all fixed here. See [SECURITY.md](SECURITY.md).

## Status

The first verification pass ran on 2026-12-04 against the code exactly as published, on PHP 8.3 with MySQL 8.0, MariaDB 10.11 and MariaDB 10.6. Since then we have fixed every bug it and the later checks found (K1 to K33 in [known-issues](../docs/known-issues.md)) and the ten findings of a security review that apply to v2 ([security-fixes](../docs/security-fixes/)). A second private audit the same day found 25 more in v2, and two independent reviews of those fixes found a few more problems; all are fixed, and each has a check that failed without its fix ([verification-audit2](../docs/verification-audit2-2026-12-04.md)).

| Area | As published | Now |
|---|---|---|
| MariaDB 10.5 and later | The installer fails | Installs and passes every check |
| Strict SQL mode (MySQL 8 and MariaDB default) | Nobody can sign up | Works |
| Automated checks (MySQL 8, non-strict) | 136 of 186 functional checks pass | 323 of 323, including a regression check per security fix |
| Coverage | No tests ship with it | Install, staff tools, a player's day, sign-up, PayPal (local stand-in), gangs, combat, battle tent, polls, two-player markets, both tick modes, page crawl |
| Page crawl | Errors on 4 pages, plus forum topics with `[img]` or `[userbox]` | 0 errors, logged in and logged out |
| Security | 10 findings from the v2.5 review apply, and a second audit found 25 | All fixed |

Checked on MySQL 8.0 (strict and non-strict), MariaDB 10.11 (strict and non-strict) and MariaDB 10.6 (strict and non-strict).

Not automated: solving the sign-up captcha, and a real PayPal payment.

## Quick start (local)

```bash
git clone https://github.com/LFStudio-x-Blackwave-Studios/mccodes-v2.git
cd mccodes-v2/dev
./run_all.sh            # builds, installs, seeds and checks it; a few minutes
# then open http://127.0.0.1:4577/login.php (the admin login is in dev/test-accounts.env)
```

[docs/local-setup.md](../docs/local-setup.md) has the details, and the root `docker-compose.yml` route. To install on hosting, see the original manual in [README.md](../README.md) or `MCCodes2_Manual.htm`.

## Docs

| Doc | What's in it |
|---|---|
| [How it works](../docs/how-it-works.md) | The request lifecycle, database, ticks and staff roles in v2, and where v2 differs from v2.5 |
| [Known issues](../docs/known-issues.md) | Every bug found (K1 to K33), with evidence and how each was fixed |
| [Security fixes](../docs/security-fixes/) | What changed for each security finding, and how to upgrade an existing game |
| [Verification, 2026-12-04](../docs/verification-2026-12-04.md) | The first pass, the fixes, the fail-first checks and the final results |
| [Second audit, 2026-12-04](../docs/verification-audit2-2026-12-04.md) | What the second audit covered, what changed, and its fail-first and final results |
| [Local setup](../docs/local-setup.md) | Running it on your machine |

## Repository layout

- Root: the game. `main` starts from the MIT release as published (tag `upstream-v2-mit`, `e911980`), and our changes are separate commits on top. [Compare with the original release](https://github.com/LFStudio-x-Blackwave-Studios/mccodes-v2/compare/upstream-v2-mit...main) to see exactly what changed.
- `dev/`: the local Docker stack and the checks.
- `docs/`: our notes.
- `upgrade/`: SQL for existing games (see [SECURITY.md](SECURITY.md)).
- `.github/`: this page and the security policy. The root `README.md` is the original manual, left as it was.

Nothing in `dev/`, `docs/` or `.github/` is needed to run the game. Don't upload them to your web host.

## v2 and v2.5

We maintain both side by side: this MIT v2, and [MCCodes v2.5](https://github.com/LFStudio-x-Blackwave-Studios/mccodes-v2.5), a community update of v2 that adds search areas, themes, demo accounts, renameable currencies, teams, an image uploader, an avatar maker and a reworked installer. Both have the same fixes where they share code, and the same kind of test harness. Pick v2 if you want the plain engine to build on, and v2.5 if you want those features. [How it works §7](../docs/how-it-works.md#7-where-v2-and-v25-differ) has the comparison.

## Contributing

Issues and pull requests are welcome. Please report security problems privately ([SECURITY.md](SECURITY.md)).

Some files carried the pre-MIT "MCCodes Customer License" notice, as they do in the official MIT release: `header.php`, the CSS and JS files and `class/bbcode_engine.php`. We replaced it with an MIT notice that keeps the original copyright line, as we did in v2.5. The repository as a whole is MIT.
