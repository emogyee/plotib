# Deploying Plotib on Render

Plotib can run as one Django web service with SQLite, Gunicorn, and WhiteNoise.
The deployment uses no external database or persistent media disk:

- Build: `pip install -r requirements.txt && python manage.py collectstatic --no-input && python manage.py migrate`
- Start: `gunicorn config.wsgi:application --bind 0.0.0.0:$PORT`
- Required secret: `SECRET_KEY` (set a stable generated value in Render)
- Production setting: `DEBUG=false`

Render provides `RENDER_EXTERNAL_HOSTNAME`; Django adds it to `ALLOWED_HOSTS`
and `CSRF_TRUSTED_ORIGINS`. For a custom domain, add the host to `ALLOWED_HOSTS`
and its HTTPS origin to `CSRF_TRUSTED_ORIGINS`. Email delivery is optional and
requires the relevant `EMAIL_*` settings.

## Important storage limitations

The database is `db.sqlite3` in the project directory, and uploads use
`media/`. Render's free service filesystem is ephemeral. SQLite changes and
uploaded profile pictures, thumbnails, and videos can be lost when the service
restarts, spins down, or is redeployed. This setup cannot guarantee that user
accounts or uploads remain available, and it is not suitable for durable
production data.

The repository currently tracks `db.sqlite3`; this file is the starting
SQLite database in a deployment. It is not automatically populated from the
existing Render PostgreSQL database. The database and media disk are separate:
database exports do not contain uploaded files.

## Back up before switching from PostgreSQL

Before deploying the SQLite configuration, make a PostgreSQL backup from an
environment that still has the existing `DATABASE_URL` configured:

```shell
pg_dump --format=custom --file=plotib-db-backup.dump "$DATABASE_URL"
```

For PowerShell, use:

```powershell
pg_dump --format=custom --file=plotib-db-backup.dump $env:DATABASE_URL
```

For a Django fixture that can be imported into a migrated SQLite database:

```shell
python manage.py dumpdata --database default --natural-foreign --natural-primary --exclude contenttypes --exclude auth.permission --indent 2 --output plotib-data.json
```

Run the fixture export from the old PostgreSQL-backed release or a local
checkout configured to connect to the existing database. Keep both backup
files private and outside the repository. Copy uploaded media separately from
`/var/data/media` and verify the off-service copy before changing or detaching
the existing disk. Do not delete the existing
`plotib-db` database or `plotib-media` disk as part of this configuration
change. A database dump can be restored to PostgreSQL; it does not by itself
transfer records into SQLite. Importing the Django fixture is a separate,
intentional step and is not performed automatically.

For example, from the existing service Shell, archive the media on the mounted
disk:

```shell
tar -czf /var/data/plotib-media-backup.tar.gz -C /var/data media
```

Then copy that archive off Render using the service's SSH/SCP connection and
verify it locally. An archive still on `/var/data` is not an independent
backup.

## Configure the existing Render service

Use the existing web service in the Render Dashboard rather than creating a
second service. Set its build and start commands as listed above, select the
Free plan only if compatible with the service's current resources, and set
`DEBUG=false` plus a stable `SECRET_KEY`. Remove old `DATABASE_URL` and
`MEDIA_ROOT` environment variables only after the new deployment and backups
are verified; this code ignores them and always uses SQLite and
`BASE_DIR / "media"`.

For an existing manually configured service, the Dashboard's Build Command is
authoritative until changed there. It must be `bash build.sh`; a command that
only runs `pip install -r requirements.txt` skips both static collection and
migrations. Confirm the deploy logs show `static files copied` and either
`No migrations to apply` or the expected migrations before relying on the
deployment.

The root `render.yaml` now describes only a Free web service. Do not sync it as
a Blueprint until Render's proposed changes have been reviewed: removing
database and disk definitions from a Blueprint can affect resources managed
by that Blueprint. In particular, do not approve any action that deletes the
existing database or disk. A service with an attached persistent disk might
not be eligible for the Free plan. The existing database and disk may also
continue to incur charges while they remain provisioned. Back up and verify
the media before making any resource or plan change; this code change does not
detach or delete either resource.

The build runs migrations against the SQLite file in the deployment. Existing
PostgreSQL records are not deleted by this change, but they will not appear in
the SQLite-backed site unless you deliberately import a fixture. The custom
media route remains enabled for local media playback, including byte-range
video requests.

HTTPS redirects, secure session and CSRF cookies, and HSTS remain enabled when
`DEBUG=false`. Keep `SECRET_KEY` stable across deploys and never commit it.
