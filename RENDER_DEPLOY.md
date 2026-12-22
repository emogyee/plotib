# Deploying Plotib on Render

The root `render.yaml` defines a Django web service, a PostgreSQL database, and a
persistent disk for uploaded videos and images. Apply it as a Render Blueprint
from the repository.

The configuration uses paid Render plans: a `0.5c-512mb` web service, a
`0.1c-256mb` Postgres database, and a 10 GB persistent disk. Check Render's
current pricing before applying the Blueprint. The disk keeps uploads between
deploys, but requires a single web-service instance and disables zero-downtime
deploys.

The first Render Blueprint already declared the `plotib-db` PostgreSQL database
and `plotib-media` disk mounted at `/var/data`; these resources predate the
startup checks. Earlier local settings used SQLite and `BASE_DIR / "media"`,
which is not durable storage on Render. The checks do not create resources:
keep using the existing database and disk, and confirm their names before
syncing a Blueprint that could provision replacements.

The Blueprint declares a generated `SECRET_KEY` and injects `DATABASE_URL`.
Render creates the generated key when the Blueprint is first applied or synced.
Deploying code to an existing service does not automatically apply Blueprint
environment-variable changes. Before deploying an existing service, verify
that its Environment settings contain a non-empty `SECRET_KEY`. If it is
missing, add one with Render's Generate option, or sync the Blueprint if the
service is Blueprint-managed. Keep the key stable across deploys and never
commit or share it; production intentionally refuses to start without it.

The Blueprint maps `DATABASE_URL` to the `connectionString` of `plotib-db`.
For an existing service, verify that this variable is present and points to
the existing database. If it is missing, add it from that database's
connection details in Render, or sync the Blueprint after confirming its
`plotib-db` resource is the existing database. Do not point the service at a
new empty database or use SQLite as a fallback; either can make existing user
accounts appear to be missing.

The service mounts the disk at `/var/data` and stores uploads in
`/var/data/media`. Django collects static files during each build and runs
migrations in the pre-deploy step. If applying the Blueprint provisions a new
Postgres database, it starts empty; local SQLite records and existing uploads
are not automatically imported.

On Render, `DEBUG` must be `false` and `DATABASE_URL` must reference the
existing `plotib-db`. The app now rejects a Render configuration that enables
debug mode or starts without a database URL rather than silently using SQLite.

## Redeploying an existing instance

When updating an existing Render deployment, keep its current `plotib-db`
database, `plotib-media` disk, and `DATABASE_URL` connection. Do not delete and
recreate either persistent resource or point the service at a newly created
database: a new database starts with no user accounts, and a new disk does not
contain existing uploads. A manual deploy does not populate missing Blueprint
variables, so confirm both `SECRET_KEY` and `DATABASE_URL` are configured
before redeploying.

Confirm the web service still mounts `plotib-media` at `/var/data` and has
`MEDIA_ROOT=/var/data/media`. Render runs database migrations before each
deploy; the current registration-email change uses Django's existing user
email field and does not require a migration. New registrations must provide an
email address, which is available in Control Panel > Users.

The app now checks at startup that `/var/data` is actually mounted and
`MEDIA_ROOT` is inside it, so it fails clearly instead of accepting uploads on
temporary instance storage. Adding a disk does not copy files that were
previously stored outside it. If an old media URL returns 404 after attaching
the disk, restore that file from a backup or upload it again from the profile
editor.

After the first successful deploy, create an administrator from the Render
service Shell:

```shell
python manage.py createsuperuser
```

The custom administrator dashboard is available at `/control-panel/` to
superusers. It provides video moderation, user and comment management, report
review, category editing, and read-only deployment settings. Django's `/admin/`
remains available as a secondary backend.

Superusers can add and edit YouTube listings from Control Panel > All Videos.
Paste a supported YouTube URL; Plotib stores the validated video ID and uses
YouTube's privacy-enhanced embed and thumbnail. Unavailable or embedding-
restricted videos retain a link to their YouTube page. The migration preserves
existing uploads as Plotib-hosted, publicly listed videos. YouTube media are
never downloaded to Plotib; removing a listing does not affect the original.

For custom domains, add the domain to `ALLOWED_HOSTS` and its HTTPS origin to
`CSRF_TRUSTED_ORIGINS` in the Render environment. Configure `EMAIL_HOST`,
`EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, and `EMAIL_USE_TLS` if
the app starts sending email.

HTTPS redirects and one-year HSTS are enabled in production. HSTS
`includeSubDomains` and `preload` remain disabled until every subdomain of a
custom domain is confirmed to use HTTPS.

The attached disk is local to one service instance; use object storage instead
if the app needs multiple instances or CDN-backed media delivery.
