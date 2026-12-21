# Agent-touch relay

Install the launcher and its sibling `images.sha256` in the protected harness directory. Install the allowlist as root-owned, mode 0644. It contains one lowercase SHA-256 per line for each approved image. The batch selects the image and digest from its pinned plan. Keep `GWB_DIR`, the pinned seed and data, the initial output template, and the relay directory in operator-controlled storage inaccessible to the agent. The relay directory must be outside `GWB_DIR`, caller-owned, and mode 0700.

Install a root-owned, mode 0644 sibling file named `relay-nginx.path` with one canonical absolute path to the root-owned nginx executable, for example `/usr/bin/nginx`. Use the real path with no symlink components. The launcher pins the relay socket and checks the executable of the listening PID using Unix peer credentials before starting QEMU. The VM supervisor repeats the check for every connection, then passes the connected descriptor to socat. Set `daemon off;` in the batch's nginx configuration so the PID that called `listen()` stays alive for the peer check. Run the listener under the batch UID and ensure that the launcher can read its `/proc/<pid>/exe` under the host's procfs and ptrace policy.

For each VM, generate the same `plan.txt`, `model.txt`, and `stop.txt` as before. Use them to prepare a fresh `SAOUT` FAT template in the private batch work directory. Pass that template and the original read-only data image to the launcher. With the batch variables set to those private paths, run

```bash
env -u GWB_FWD -u GWB_NONET GWB_DIR="$run_store" \
    GWB_IMAGE="$installed_image" GWB_IMAGE_SHA256="$installed_sha" \
    GWB_SEED_ISO="$seed_iso" GWB_DATA_IMAGE="$data_image" \
    GWB_FAT_OUTPUT="$output_template" GWB_RELAY="$relay_dir/api.sock" \
    GWB_MEM_MIB=3072 GWB_ACCEL=tcg \
    python3 -I /usr/local/lib/lab-harness/boot_net.py "$run_name"
```

Leave `GWB_LOCK` unset if the batch already holds the machine lock. Otherwise let the harness take it. Relay runs use the forwarding timeout, including the lock wait. Keep the batch's wall-clock stop under the supervising unit.

The batch still owns nginx, key handling, model and request restrictions, rate, call and USD caps, plan selection and resumption, and result collection. Keep the live call and USD watchdog in a separate supervising unit with its own task budget. It should read nginx's live accounting and stop the VM unit when a cap is reached or accounting becomes unavailable. Start the VM only once the watchdog is active and bind the VM unit's lifetime to the watchdog unit. The launcher allows eight concurrent relay workers and rejects further handoffs until a slot frees up. The supervisor stops the VM if it cannot open a verified upstream or fork a relay worker. QEMU can also create handoff helpers whose connect attempts are bounded. The batch must set `TasksMax` and `MemoryMax` on the VM unit to limit the aggregate resource use of the VM, helpers, and relay workers.

Batch v2 serves Anthropic requests on `/v1/messages` and OpenAI requests on `/v1/responses`. Collect from `runs/$run_name/out` and the adjacent serial and provenance records in the private run store. Screen artifacts for the key before publishing them. Treat earlier published results as untrusted when resuming.

The harness owns image, seed, data and FAT-template staging, the overlay, the port-80 Unix relay, and provenance. It records hashes of the staged seed, data and initial FAT template. The batch must verify those inputs against its pinned plan before handing them to the launcher. The harness extracts FAT output with Bubblewrap inside a bounded temporary filesystem. Files over 64 MiB are skipped and recorded in `fat-extraction.log`. The harness validates and publishes the remaining flat files under the 300 MiB total cap. The batch should drop its own QEMU invocation, overlay creation, and extraction of `out.img`. Publish screened results only after collection from the private run store and avoid staging or reopening trusted files in agent-writable paths.

The launcher stops the VM with status 125 when serial output exceeds 100 MiB and publishes the capped `serial.log` after the VM exits.

Before switching the batch, run a post-installation dry run on the deployment host. Confirm that nginx runs with `daemon off;` and that the PID that called `listen()` stays alive with a readable `/proc/<pid>/exe`. Verify that the nginx peer check, the connection through `/proc/self/fd/N`, and the socat descriptor handoff work with the installed QEMU and nginx. Exercise the external watchdog and the Bubblewrap FAT path, including an oversized file alongside a small file. Verify the campaign cutoff and whether the forwarding timeout permits the planned VM batches. The procfs-to-socat and full-queue handoff tests skip in sandboxes that refuse Unix socket setup.
