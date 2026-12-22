# Deploying Plotib on Render

The root `render.yaml` defines a Django web service, a PostgreSQL database, and a
persistent disk for uploaded videos and images. Apply it as a Render Blueprint
from the repository.

The configuration uses paid Render plans: a `0.5c-512mb` web service, a
`0.1c-256mb` Postgres database, and a 10 GB persistent disk. Check Render's
current pricing before applying the Blueprint. The disk keeps uploads between
deploys, but requires a single web-service instance and disables zero-downtime
deploys.

Render generates `SECRET_KEY` and injects `DATABASE_URL`. The service mounts the
disk at `/var/data` and stores uploads in `/var/data/media`. Django collects
static files during each build and runs migrations in the pre-deploy step.
The new Postgres database starts empty; local SQLite records and existing
uploads are not automatically imported.

On Render, `DEBUG` must be `false` and `DATABASE_URL` must reference the
existing `plotib-db`. The app now rejects a Render configuration that enables
debug mode or starts without a database URL rather than silently using SQLite.

## Redeploying an existing instance

When updating an existing Render deployment, keep its current `plotib-db`
database, `plotib-media` disk, and `DATABASE_URL` connection. Do not delete and
recreate either persistent resource or point the service at a newly created
database: a new database starts with no user accounts, and a new disk does not
contain existing uploads.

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
