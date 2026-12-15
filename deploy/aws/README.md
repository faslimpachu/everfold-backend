# Everfold API on AWS EC2

The Django API, background worker (with the scheduler), PostgreSQL and Redis run with Docker on one Ubuntu
EC2 instance. Caddy in front gives the API automatic HTTPS. The storefront runs on Vercel and calls this API.

```
visitor ──https──► Vercel (storefront, everfold-frontend repo)
                    │  /api/v1/*, /media/* forwarded to the API with the visitor's IP + EDGE_PROXY_SECRET
                    ▼
                  EC2: Caddy (80/443, HTTPS) ──► api (gunicorn) ──► postgres, redis
                                                 worker (Celery + scheduler: PDFs, messages, photo retention)
```

It starts as a **staging (test) site**: hidden from Google, test payments only (`PAYMENT_PROVIDER=mock`),
ordering off (`COMMERCE_ENABLED=false`), customer files on the server's disk.

## 1. On AWS (you)

1. **Region:** Mumbai (`ap-south-1`) is closest to customers in India.
2. **Instance:** Ubuntu Server 24.04 LTS. `t3.small` (2 GB) is the comfortable minimum. `t3.micro` (1 GB) works
   for a test site with ordering off, using the swap that setup adds. Before ordering opens, use at least
   `t3.medium` (4 GB): one print-PDF render peaks at about 340 MB.
3. **Disk:** 20 GB gp3 or more.
4. **Security group:**
   - 22 (SSH) from **your IP only**;
   - 80 and 443 (HTTP/HTTPS) from anywhere;
   - nothing else. PostgreSQL and Redis are never exposed.
5. **Elastic IP:** allocate one and associate it with the instance, so the address survives restarts.
6. **DNS:** at your domain provider, add an `A` record for the API host (e.g. `api.<your-domain>`) pointing to
   the Elastic IP. HTTPS starts only once this resolves.
7. *(Optional, for backups to S3 or S3 file storage later)* Create an IAM role with access to your bucket and
   attach it to the instance. Containers read the role through the instance metadata service. If they can't,
   set the instance's metadata "hop limit" to 2.

## 2. On the server (first time)

```bash
git clone https://github.com/faslimpachu/everfold-backend.git
cd everfold-backend
sudo bash deploy/aws/setup-server.sh
exit                                   # log out and back in, so your user can run Docker
```

```bash
cd ~/everfold-backend/deploy/aws
./configure.sh      # asks: API domain, storefront domain, email, WhatsApp keys; generates every other secret
./deploy.sh         # builds, migrates, starts; prints the health-check URL
```

You type the WhatsApp token yourself; it is hidden as you type and stored only in `.env.production`
(readable only by your user, never committed).

## 3. The shop's content

A new database is empty. From **your PC** (PowerShell, project folder):

```powershell
.\deploy\aws\upload-catalogue.ps1 -Server <elastic-ip-or-dns> -Key C:\path\to\your-key.pem
```

Then on the server run `./deploy.sh --no-pull`. It imports the designs, products, pages and images once,
and only into a shop with no products yet. Customers, orders, carts and uploaded photos are never copied.

Create the first staff account on the server:

```bash
docker compose --env-file .env.production run --rm api python manage.py create_admin --phone <your number> --name "<name>"
```

Staff sign in at `<storefront>/staff/login` with a WhatsApp code, plus the authenticator code that
`create_admin` sets up. With a Meta test account, the staff number must be on its allowed-recipients list.

## 4. Vercel (storefront)

Import the `everfold-frontend` repo in Vercel with **Root Directory `apps/web`**. On the server,
`./vercel-values.sh` prints the environment variables to paste into the Vercel project. Two of them are
secrets, so run it only when you're about to paste them, and don't share the output.

## 5. Updating

After pushing new code to GitHub (`bash scripts/publish-github.sh "…"` on your PC):

```bash
cd ~/everfold-backend/deploy/aws && ./deploy.sh
```

## Everyday commands (in `deploy/aws`)

| What | Command |
|---|---|
| Status | `docker compose --env-file .env.production ps` |
| Logs | `docker compose --env-file .env.production logs -f --tail=100 api worker` |
| Django shell | `docker compose --env-file .env.production exec api python manage.py shell` |
| Backup now | `./backup.sh` (nightly at 02:30 is already scheduled; kept 14 days in `/var/backups/everfold`) |
| Restart | `docker compose --env-file .env.production restart api worker` |

## Going live later (not now)

- Set `ENVIRONMENT=production`.
- Move customer files to a private S3 bucket (`PRIVATE_STORAGE_BACKEND=s3`, `S3_BUCKET`, `S3_REGION`, with the
  instance's IAM role). Production refuses to start without it.
- Use Razorpay live keys, `WHATSAPP_MESSAGE_MODE=template` and `STAFF_REQUIRE_AUTHENTICATOR=true`.
- Set `BACKUP_S3_BUCKET` so backups leave the server.
- Run `docker compose --env-file .env.production exec api python manage.py check --deploy` before announcing.
