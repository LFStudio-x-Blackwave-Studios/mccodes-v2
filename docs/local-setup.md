# Run MCCodes v2 locally

There are two ways to run it: the dev harness in this repo (recommended), or the `docker-compose.yml` in the repo root.

## Option A: the dev harness (recommended)

You need Docker with Compose and Python 3. Nothing else is installed on your machine.

```bash
cd dev
./run_all.sh
```

That one command:

1. Copies the game files (the repo root, without `.git`, `.github`, `dev` and `docs`) into `dev/site/`. Your checkout is never touched.
2. Builds a PHP 8.3 + Apache image with `mysqli` and `gd`, full error reporting, and `AllowOverride All` as on shared hosting.
3. Starts MySQL 8.0 on tmpfs, so every run starts with an empty database.
4. Runs the web installer the way a person would. A random admin password is saved in `dev/test-accounts.env`, which git ignores.
5. Runs every check: `verify_seed` and `verify_play`, the extended scripts, the security regression checks and the follow-ups, then a crawl of every page logged in and logged out. `dev/out/summary.txt` has one line per script.

Then open <http://127.0.0.1:4577/login.php> and log in with the admin details from `dev/test-accounts.env`, or as `tester1`, whose password is the admin password reversed.

Useful settings:

| Setting | Default | Meaning |
|---|---|---|
| `DB_IMAGE` | `mysql:8.0` | e.g. `mariadb:10.11`, `mariadb:10.6` |
| `SQL_MODE` | `loose` | `strict` keeps the database's default strict mode |
| `MCC_PAYPAL_MOCK` | off | `1` adds a local stand-in for PayPal's post-back, so the PayPal checks run instead of skipping |
| `MCC_SUBNET` | `10.250.77.0/24` | Docker network for the stack; change it if it clashes |
| `MCC_WEB_PORT`, `MCC_DB_PORT`, `COMPOSE_PROJECT_NAME` | `4577`, `33077`, `mcc2` | Run a second stack next to the first |
| `MCC_RUN_DIR` | `dev/` | Where `site/`, `logs/` and `out/` go |
| `MCC_SITE_PATCH`, `MCC_SITE_UNPATCH` | none | Apply a patch to the copy, or take one out with `git apply -R`. We used these for the first pass on MariaDB and to show each security check failing without its fix |

Other scripts:

- `./reset.sh`: fresh copy and empty database, with no install.
- `./install.sh`: run the installer only.
- `./matrix.sh`: run everything on each database and SQL mode. `MCC_COMBOS="mariadb:10.6/loose"` limits it.
- `python3 -I mcc.py GET staff.php`: fetch any page as the admin and print it as text. Add `--user tester1 --pass …` to fetch it as the player.
- `python3 -I dumpforms.py gym.php …`: list the forms and fields on pages.

Ports are bound to `127.0.0.1` only: the web server on 4577 and MySQL on 33077 (user `root`, password `rootpass1`, database `mccv2`). These are throwaway local values.

Stop it with `docker compose down -v` inside `dev/`.

The harness is adapted from the one we wrote for [MCCodes v2.5](https://github.com/LFStudio-x-Blackwave-Studios/mccodes-v2.5) (its `dev/` folder). v2 has its own checks for the parts v2.5 doesn't share, and leaves out v2.5's themes, search areas, demo accounts and uploads.

### Things you will notice

- The installer turns timestamp mode on, so ticks run "cronless", on page loads. Staff can switch to real crontab mode in Basic Settings; `verify_crons.py` checks both.
- After a complete install the installer deletes itself and its header and footer. To install again, start from a fresh copy (`./reset.sh`).

## Option B: the root `docker-compose.yml`

From the repo root:

```bash
docker compose up -d --build
```

Then open <http://localhost:4567/>. For the database, enter host `db`, user `root`, password `rootpass1` and database `mccv2`. phpMyAdmin is at <http://localhost:4569/>. All ports are bound to this machine only.

This mounts your checkout into the container, so the installer writes `config.php` into it and deletes `installer.php`, `installer_head.php` and `installer_foot.php` from it. Use a copy if you want to keep the checkout clean.

## Option C: hosting

The original manual is `MCCodes2_Manual.htm` and the root `README.md`. Before you put a game online, read [SECURITY.md](../.github/SECURITY.md).
