# Agent-touch relay

Install the launcher and its sibling `images.sha256` in the protected harness directory. Install the allowlist as root-owned, mode 0644. It contains one lowercase SHA-256 per line for each approved image. The batch selects the image and digest from its pinned plan. Keep `GWB_DIR`, the pinned seed and data, the initial output template, and the relay directory in operator-controlled storage inaccessible to the agent. The relay directory must be outside `GWB_DIR`, caller-owned, and mode 0700.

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

The batch still owns nginx, key handling, model and request restrictions, rate, call and USD caps, plan selection and resumption, pinned seed/data verification, and result collection. Configure the batch's nginx to forward OpenAI requests on `/v1/responses` and `/v1/chat/completions` and Anthropic requests on `/v1/messages`. Collect from `runs/$run_name/out` and the adjacent serial and provenance records in the private run store. Screen artifacts for the key before publishing them. Treat earlier published results as untrusted when resuming.

The harness owns image, seed, data and FAT-template staging, the overlay, the port-80 Unix relay, and provenance. It extracts FAT output with Bubblewrap into a bounded temporary filesystem, then validates and publishes flat files under the 64 MiB per-file and 300 MiB total caps. The batch should drop its own QEMU invocation, overlay creation, and extraction of `out.img`. Publish screened results only after collection from the private run store and avoid staging or reopening trusted files in agent-writable paths.

Before switching the batch, preflight the Bubblewrap FAT path on the deployment host and wire its live USD and serial-size monitoring. The harness publishes `serial.log` after the VM exits. Verify the campaign cutoff and whether the forwarding timeout permits the planned VM batches.
