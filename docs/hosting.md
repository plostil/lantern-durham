# Putting the site online

The live site uses two services, both in Frankfurt:

- [Render](https://render.com) runs the website, from the `Dockerfile` in this repository.
- [Neon](https://neon.com) holds the database.

Both have a free plan. Checked in December 2026:

| | Free plan | What it means here |
|---|---|---|
| Render | Sleeps after 15 minutes without visitors. 750 hours a month | The first visit after a quiet spell takes about a minute. Open the site before showing it to anyone |
| Neon | 1 GB of storage, 100 compute hours and 5 GB of traffic a month. Sleeps after 5 minutes | Ample for a demonstration. If a limit is reached, the database stops until the next month |

Render's own free database is not used because it is deleted after 30 days.

## Set it up

### 1. Make the database

1. Create an account at Neon and a new project. Choose the **AWS Europe (Frankfurt)** region. If asked for a Postgres version, choose 17.
2. Open **Connect**. Turn **Connection pooling off**. The address must not contain `-pooler`; the site refuses to start if it does.
3. Copy the address that starts with `postgresql://`. It contains a password, so do not put it in a file, a message or a screenshot.

### 2. Make the website

1. Create an account at Render and choose **New**, then **Blueprint**.
2. Connect GitHub. Give Render access to **this repository only**.
3. Choose the repository. Render reads `render.yaml` and asks for `DATABASE_URL`. Paste the Neon address there.
4. Approve it. The first build takes several minutes.

When it starts, the site creates its tables, loads the figures, reads them back to check them, and makes one admin account. Nothing else has to be run.

### 3. Sign in

1. In Render, open the service and then **Environment**. Reveal `LANTERN_FIRST_ADMIN_PASSWORD`.
2. Open the site's address, choose **Sign in**, and use the username `demo-admin` with that password. Choose your own when asked.
3. Under **Accounts**, make two officer accounts with made-up usernames.

The first password stops working as soon as you replace it. Later starts never make a second admin.

### 4. Check it

- Two people sign in on different devices. One adds an entry, and the other sees it within 15 seconds.
- Under **Change record**, the entry shows who added it.
- Enter a wrong password six times. The sixth try is told to wait 15 minutes. This should hold for one person without affecting someone on another connection.

## Look after it

**Update the site.** Nothing goes live until you start a manual deploy from the service's page in Render. If the new figures are refused, the version already running stays up. If the update adds a file to `db/`, take a backup first: going back to an earlier version in Render does not undo changes to the database.

The exception is `render.yaml`. Render can apply changes to that file as soon as they reach GitHub. To prevent that, turn off **Auto Sync** in the Blueprint's settings.

The commands below run on your own computer. Set up Python as in [running.md](running.md#run-the-pipeline), and start Docker for the first two. Each asks for the Neon address, which stays hidden and is forgotten when the command ends. Do not set `DATABASE_URL` to the live address yourself: the tests and `load` would then use the live database.

**Back up.** The figures can always be loaded again from this repository. Accounts, entries and the change record cannot. Neon's free plan can go back only 6 hours, so take a copy before a demonstration or an update:

```bash
python -m lantern backup
```

It saves a dated file, checks that it can be read, and never replaces an older one. The file holds password hashes, so keep it private. Git ignores it.

**Restore.** Make a new, empty Neon project, then give its address when asked:

```bash
python -m lantern restore lantern-2026-12-27-120000.dump
```

Change `DATABASE_URL` in Render to the new address and deploy. Sign in and look at **Accounts**: anyone disabled, and any password reset, since the copy was made will need doing again. When all is well, delete the old Neon project.

**Let an admin back in.**

```bash
python -m lantern admin demo-admin
```

**Take it down.** Delete the service in Render, the project in Neon, and every backup file. Together they hold every account and entry.

## Settings

| Name | Purpose |
|---|---|
| `DATABASE_URL` | The database's direct address. Secret |
| `LANTERN_FIRST_ADMIN_PASSWORD` | Used once, when there is no admin yet. Secret |
| `LANTERN_FIRST_ADMIN` | The first admin's username. `demo-admin` if not set |
| `LANTERN_IP_HEADER` | The header in which the host puts a visitor's real address, used only to slow down password guesses. It must be one that visitors cannot fill in themselves |
| `HOST`, `PORT` | Where the server listens. The Dockerfile and Render set these |

Run one copy of the server. It counts failed sign-ins in its own memory.
