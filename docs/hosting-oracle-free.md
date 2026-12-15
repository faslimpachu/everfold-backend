# Hosting Everfold for free on Oracle Cloud

This puts the whole site (storefront, API, background worker, database, Redis and automatic
HTTPS) on one free Oracle Cloud server in India, using the files in `deploy/oracle/`.

It starts as a **test site**: hidden from Google, test payments only, real login codes on
WhatsApp. "Going live" at the end lists what to change for real customers.

**Cost:** ₹0 for the server. A domain name costs roughly ₹500 to 1,000 a year (optional for testing,
see step 4). Oracle's free terms change from time to time: check them when you sign up.

---

## 1. Create an Oracle Cloud account

1. Go to **oracle.com/cloud/free** and choose **Start for free**.
2. **Home region:** pick **India West (Mumbai)** or **India South (Hyderabad)**. This cannot be
   changed later, and free servers can only be created in the home region.
3. A credit or debit card is needed to confirm your identity. The free tier does not charge it.

## 2. Create the server

Oracle console > **Compute > Instances > Create instance**:

| Setting | Choose |
| --- | --- |
| Name | `everfold` |
| Image | **Canonical Ubuntu 24.04** (Change image > Ubuntu) |
| Shape | Change shape > **Ampere** > **VM.Standard.A1.Flex**, **4 OCPUs, 24 GB memory** (the free maximum) |
| Networking | Keep the default new network; **Assign a public IPv4 address**: yes |
| SSH keys | **Generate a key pair for me** > **Save private key**. Keep this file safe: it is the only way in |
| Boot volume | Specify a custom size: **100 GB** (free up to 200 GB in total) |

Click **Create**. When it shows **Running**, copy the **Public IP address**.

**"Out of capacity"?** Free Ampere servers are popular. Try again later, try another
availability domain in the same screen, or start with 2 OCPUs / 12 GB (enough for this site).

## 3. Open the web ports in Oracle's network

The server has its own firewall (opened by the setup script) **and** Oracle's network firewall:

Instance page > **Subnet** link > **Security Lists** > the default list > **Add Ingress Rules**:

| Source CIDR | Protocol | Destination port |
| --- | --- | --- |
| `0.0.0.0/0` | TCP | `80` |
| `0.0.0.0/0` | TCP | `443` |
| `0.0.0.0/0` | UDP | `443` |

## 4. Point a domain at the server

**With your own domain (recommended):** add the domain to **Cloudflare** (free plan) and create:

| Type | Name | Content | Proxy |
| --- | --- | --- | --- |
| A | `@` (or e.g. `test`) | your server's public IP | **DNS only** (grey cloud) for now |
| A | `www` | your server's public IP | DNS only |

After the site works over HTTPS (step 6), switch both to **Proxied** (orange cloud) and set
Cloudflare **SSL/TLS > Overview** to **Full (strict)**.

**No domain yet?** Use the free name `<your-ip-with-dashes>.sslip.io`, for example
`140-238-12-34.sslip.io`. It points to your IP automatically and gets a real HTTPS certificate.
Good for testing only.

## 5. Send the site from your PC

In PowerShell on this PC, from the project folder (`CALENDER APP`):

```powershell
.\deploy\oracle\upload.ps1 -Server <PUBLIC-IP> -Key C:\path\to\ssh-key-2026-xx-xx.key
```

This exports your current catalogue (designs, products, pages, prices, delivery rates and images),
packs the code **without** any `.env` secrets, local databases, test orders or customer photos,
and copies both to `~/everfold` on the server. It stops if a secrets file slips into the package.

Windows may complain that the key file is "too open". Fix it once with:

```powershell
icacls C:\path\to\ssh-key.key /inheritance:r /grant:r "$($env:USERNAME):(R)"
```

## 6. Set up and start the site (on the server)

Connect:

```powershell
ssh -i C:\path\to\ssh-key.key ubuntu@<PUBLIC-IP>
```

Then, on the server:

```bash
cd ~/everfold/deploy/oracle
sudo bash setup-server.sh        # Docker, firewall, swap, security updates, nightly backup
exit                             # log out once so Docker works without sudo
```

Connect again, then:

```bash
cd ~/everfold/deploy/oracle
./configure.sh                   # asks for the domain, email and WhatsApp keys; generates all other secrets
./deploy.sh                      # first build takes 10 to 20 minutes
```

`configure.sh` writes `.env.production`, readable only by you. Passwords and keys are generated
randomly; the WhatsApp token is typed hidden. To change a setting later:
`nano ~/everfold/deploy/oracle/.env.production`, then `./deploy.sh`.

Open `https://<your-domain>`. The first HTTPS certificate can take a minute.

## 7. Make yourself the admin

```bash
cd ~/everfold/deploy/oracle
docker compose --env-file .env.production run --rm api python manage.py create_admin --phone 97XXXXXXXX --name "Your name"
```

Log in at `https://<your-domain>/login` with that number. The code arrives on WhatsApp.
Until Meta approves the templates (`WHATSAPP_MESSAGE_MODE=text`), first send any message to the
WhatsApp test number from your phone; plain-text codes are only delivered within 24 hours of that.
Meta's test number only delivers to the numbers you verified in the Meta dashboard.

There is deliberately no fixed test code on the server: anyone could use it to log in as admin.

## Updating the site later

On your PC (code only, keeps the server's shop data and orders):

```powershell
.\deploy\oracle\upload.ps1 -Server <PUBLIC-IP> -Key C:\path\to\ssh-key.key -SkipCatalogue
```

On the server: `cd ~/everfold/deploy/oracle && ./deploy.sh`. Database changes apply automatically.

Without `-SkipCatalogue` the catalogue export is uploaded too, but it is only imported into a shop
that has no products yet; edits made in the server's admin are never overwritten.

## Everyday commands (on the server, in `~/everfold/deploy/oracle`)

| Task | Command |
| --- | --- |
| See what is running | `docker compose --env-file .env.production ps` |
| Live logs | `docker compose --env-file .env.production logs -f --tail=100 api web worker` |
| Restart everything | `docker compose --env-file .env.production restart` |
| Stop the site | `docker compose --env-file .env.production down` (data is kept) |
| Run a backup now | `./backup.sh` |
| Check WhatsApp | `docker compose --env-file .env.production run --rm api python manage.py whatsapp_check --to 97XXXXXXXX` |

## Backups

`backup.sh` runs every night at 02:30 (server time, UTC unless changed). It saves the database
and all uploaded files to `/var/backups/everfold`, keeping 14 days.

A backup on the same server does not survive losing the server. For a copy elsewhere, create a
**Cloudflare R2** bucket (free up to 10 GB), an R2 API token with access to it, and fill in the
`BACKUP_S3_*` lines in `.env.production` (endpoint `https://<account-id>.r2.cloudflarestorage.com`).

### Restoring a backup

```bash
cd ~/everfold/deploy/oracle
DC="docker compose --env-file .env.production"
$DC stop api worker beat web
$DC exec -T postgres pg_restore -U everfold -d everfold --clean --if-exists < /var/backups/everfold/db-YYYYMMDD-HHMM.dump
docker run --rm -v everfold_publicmedia:/m/public -v everfold_privatedata:/m/private -v /var/backups/everfold:/b alpine \
  tar xzf /b/files-YYYYMMDD-HHMM.tar.gz -C /m
$DC up -d
```

## Things to know about the free server

- **No uptime guarantee or support.** Fine for testing and early orders; move to a paid server
  (the same `deploy/oracle` files work on any Ubuntu server) once orders are regular.
- **Idle reclamation:** Oracle may reclaim Always Free servers it considers idle. Upgrading the
  account to Pay As You Go (still ₹0 if you stay within the free limits) avoids this, according
  to Oracle's terms at the time of writing. Check the current terms.
- **Keep the SSH key safe.** Losing it means losing access to the server.

## Going live (real customers)

In `.env.production`, then `./deploy.sh`:

1. `ENVIRONMENT=production` and `PUBLIC_ENVIRONMENT=production` (lets Google index the site and
   turns on strict safety checks: the API refuses to start if anything below is missing).
2. **Payments:** `PAYMENT_PROVIDER=razorpay` with live `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`,
   `RAZORPAY_WEBHOOK_SECRET`. In the Razorpay dashboard, add the webhook URL
   `https://<domain>/api/v1/payments/webhooks/razorpay/` with the same webhook secret.
3. **Customer files:** a private R2 bucket: `PRIVATE_STORAGE_BACKEND=s3` and the `S3_*` lines.
4. **WhatsApp:** your own verified business number (not the test number), approved templates,
   and `WHATSAPP_MESSAGE_MODE=template`.
5. **Email:** `EMAIL_PROVIDER=resend` (or `smtp`) with its keys, and `DEFAULT_FROM_EMAIL` on your domain.
6. Cloudflare proxy on (orange cloud) with SSL **Full (strict)**.
