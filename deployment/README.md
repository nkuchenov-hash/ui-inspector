# Private single-user launch on a Linux host

This is a **trusted single-user** deployment profile, not a hardened public web service.
Do not expose port 8765 publicly, reverse-proxy the panel to the internet, or use this
configuration to audit untrusted applications. The browser and app share a user context.
Separate browser workers and enforced network egress are still required for hostile
targets or multi-user hosting. No infrastructure has been provisioned by this guide.

## Prerequisites

A dedicated non-root Linux account, SSH access, Git, Python 3.12, Node.js 22,
and the Chromium system libraries. A supported OS such as Ubuntu 24.04 is
recommended. Use authorized test environments and least-privilege Git credentials.
Do not mount production secrets or private SSH keys into any browser worker.

## Install a reviewed revision

```sh
umask 077
mkdir -p "$HOME/apps"
git clone https://github.com/nkuchenov-hash/ui-inspector.git "$HOME/apps/ui-inspector"
cd "$HOME/apps/ui-inspector"
# Check out the reviewed and CI-verified commit before installation.
git checkout --detach REVIEWED_COMMIT_SHA
npm ci --ignore-scripts
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m playwright install chromium
.venv/bin/python -m unittest discover -s tests -v
```

If Chromium libraries are missing, have the server administrator install the
Playwright OS dependencies for the supported host. Do not run the application as root.
Keep the checkout, reports and Git credential storage readable only by the operator.

## Run and connect

On the server:

```sh
umask 077
cd "$HOME/apps/ui-inspector"
.venv/bin/python app.py --no-open --home "$HOME/.ui-inspector" --port 8765
```

On the trusted client, use a separate terminal:

```sh
ssh -N -L 127.0.0.1:8765:127.0.0.1:8765 operator@YOUR_SERVER
```

Open the authenticated launch URL printed by the server, using the original port
and 127.0.0.1. Treat the launch URL as a password; never publish it in CI artifacts
or send it through a public chat. It remains valid for the process lifetime.
The tunnel encrypts traffic; the local loopback cookie is not suitable for
a public HTTP deployment.

The anonymous loopback liveness probe is:
```sh
curl --fail http://127.0.0.1:8765/healthz
```
It verifies that the HTTP process responds, not that Chromium or the AI provider works.

For a persistent trusted single-user launch, copy the example user-level systemd
unit to `~/.config/systemd/user/ui-inspector.service`, review the paths and use
`systemctl --user daemon-reload` then `systemctl --user start ui-inspector`.
Do not enable it until the test launch works. Use `journalctl --user -u ui-inspector`
privately to find the launch link; it contains the session secret. Restrict journal
access to trusted operators. Reboot persistence depends on the host's user-manager
configuration. To stop: `systemctl --user stop ui-inspector`.

## Acceptance remains open

- Verify host access, storage persistence and ownership with the operator.
- Verify loopback binding and firewall rules, SSH-only access and backups.
- Run a real authenticated panel self-audit on the deployed commit.
- Verify a read-only private repository checkout and test environment.
- Separate and isolate Chromium workers before exposing multi-user or untrusted audits.
- Do not claim a live deployment until these checks and a private access URL exist.
