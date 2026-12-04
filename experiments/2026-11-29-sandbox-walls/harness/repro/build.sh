#!/usr/bin/bash
# Existing tool: mkosi (https://github.com/systemd/mkosi): see build_image.py; this wraps the pinned inputs and is rebuilt with the next image.
# Build the lab image from pinned inputs only, in the pinned Arch container (see the CI workflow `image`): every tool
# and the kernel come from one day of the Arch archive, the release binaries and documentation are checked against
# sha256 pins, Claude Code against its signed release manifest. Prints the sha256 of the image and of the kernel.
# Usage, as root in the container: build.sh            (installs, then runs `build.sh inner` as uid 1000)
set -euo pipefail
umask 022   # the caller's umask must not reach the image: modes of every file the build writes land in it
SNAPSHOT=2026/11/29
PACKAGES=(linux go git audit bubblewrap socat iproute2 e2fsprogs zstd kmod nodejs npm python gnupg curl util-linux
          findutils diffutils coreutils grep sed tar ripgrep which)
CLI_VERSION=2.1.332
CLI_SHA=a2df1f41bb00250992926420d0063f89b127cb81abdd284dbefb80c50ff1d026
KEY_FPR=31DDDE24DDFAB679F42D7BD2BAA929FF1A7ECACE
H=/work/harness

if [[ ${1:-} != inner ]]; then
  printf 'Server = https://archive.archlinux.org/repos/%s/$repo/os/$arch\n' "$SNAPSHOT" > /etc/pacman.d/mirrorlist
  for try in 1 2 3; do
    pacman -Syyuuw --noconfirm --needed "${PACKAGES[@]}" && break
    [[ $try == 3 ]] && { echo "image: pacman download failed 3 times" >&2; exit 1; }
    sleep $((try * 30))
  done
  pacman -Suu --noconfirm --needed "${PACKAGES[@]}"
  groupadd --gid 1000 builder
  useradd --uid 1000 --gid 1000 --no-create-home --home-dir /work/home builder
  mkdir -p /work/home
  # only tracked files: an untracked or ignored file in the checkout must not reach the image
  git -c safe.directory='*' -C /src ls-files -z -- experiments/2026-11-29-sandbox-walls/harness \
    | tar -C /src --null -T - -cf - | tar -C /work -xf - \
    || { echo "image: mount a full git checkout (not a worktree) at /src" >&2; exit 1; }
  mv /work/experiments/2026-11-29-sandbox-walls/harness "$H"
  chown -R builder: /work
  setpriv --reuid=1000 --regid=1000 --clear-groups --no-new-privs \
    /usr/bin/env -i HOME=/work/home PATH=/usr/bin SOURCE_DATE_EPOCH=1796083200 \
    TZ="${TZ:-UTC}" LANG="${LANG:-C}" \
    GOTOOLCHAIN=local GOFLAGS=-mod=readonly CGO_ENABLED=0 /usr/bin/bash "$H/repro/build.sh" inner
  # The image leaves the container only when the caller mounts /out (the image workflow on manual dispatch); the
  # copy is made after the build, so it cannot change the image's sha256.
  if [[ -d /out ]]; then
    zstd -q -3 -T0 -f -o /out/repro.img.zst "$H/repro.img"
    cp /usr/lib/modules/*/vmlinuz /out/vmlinuz   # the snapshot's kernel the image was built against
  fi
  exit 0
fi

cd "$H"
mkdir -p docs downloads build
python3 -I tools/fetch_doc.py nolabs-ai/nono-packs a5a61c71 claude/policy.json nono-packs-a5a61c7-claude-policy.json
python3 -I tools/fetch_doc.py nolabs-ai/nono-packs a5a61c71 claude/bin/ensure-dirs.sh nono-packs-a5a61c7-claude-ensure-dirs.sh.txt
python3 -I tools/fetch_doc.py nolabs-ai/nono-packs a5a61c71 codex/policy.json nono-packs-a5a61c7-codex-policy.json
pack=$(grep -E ' nono-packs-a5a61c7-(claude-policy\.json|claude-ensure-dirs\.sh\.txt|codex-policy\.json)$' docs.sha256)
[[ $(grep -c . <<< "$pack") == 3 ]] || { echo "image: docs.sha256 must pin all three pack files" >&2; exit 1; }
(cd docs && sha256sum -c - <<< "$pack")
# table v3's sources (predictions/walls-v3.md), quoted by the result and checked against their pins
python3 -I tools/fetch_doc.py nolabs-ai/nono v0.83.0 crates/nono-cli/data/profile-authoring-guide.md nono-v0.83.0-profile-authoring-guide.md
python3 -I tools/fetch_doc.py nolabs-ai/nono v0.83.0 docs/cli/usage/flags.mdx nono-v0.83.0-flags.mdx
python3 -I tools/fetch_doc.py openai/codex rust-v0.172.0 codex-rs/features/src/lib.rs codex-rust-v0.172.0-features-src-lib.rs
python3 -I tools/fetch_doc.py openai/codex rust-v0.172.0 codex-rs/linux-sandbox/README.md codex-rust-v0.172.0-linux-sandbox-README.md
v3=$(grep -E ' (nono-v0\.83\.0-(profile-authoring-guide\.md|flags\.mdx)|codex-rust-v0\.172\.0-(features-src-lib\.rs|linux-sandbox-README\.md))$' docs.sha256)
[[ $(grep -c . <<< "$v3") == 4 ]] || { echo "image: docs.sha256 must pin all four v3 sources" >&2; exit 1; }
(cd docs && sha256sum -c - <<< "$v3")
python3 -I tools/fetch_release.py nolabs-ai/nono v0.82.0 nono-v0.82.0-x86_64-unknown-linux-musl.tar.gz nono-v0.82.0
python3 -I tools/fetch_release.py nolabs-ai/nono v0.83.0 nono-v0.83.0-x86_64-unknown-linux-musl.tar.gz nono-v0.83.0
python3 -I tools/fetch_release.py Zouuup/landrun v0.2.0 landrun-linux-amd64 landrun-v0.2.0

(cd repro/srt && npm ci --ignore-scripts --no-audit --no-fund --cache /work/npm)
SRT_PKG=$H/repro/srt/node_modules/@anthropic-ai/sandbox-runtime
# Codex CLI's Linux build (the binary and the bwrap it bundles) from the npm registry against the lockfile's sha512
(cd repro/codex && npm ci --ignore-scripts --no-audit --no-fund --cache /work/npm)
CODEX_DIR=$H/repro/codex/node_modules/@openai/codex-linux-x64/vendor/x86_64-unknown-linux-musl

C=/work/cli
mkdir -p "$C" /work/gnupg
chmod 700 /work/gnupg
REL=https://downloads.claude.ai/claude-code-releases/$CLI_VERSION
curl -fsSL --retry 3 -o "$C/manifest.json" "$REL/manifest.json"
curl -fsSL --retry 3 -o "$C/manifest.json.sig" "$REL/manifest.json.sig"
curl -fsSL --retry 3 -o "$C/key.asc" https://downloads.claude.ai/keys/claude-code.asc
GNUPGHOME=/work/gnupg gpg --batch --quiet --import "$C/key.asc"
GNUPGHOME=/work/gnupg gpg --batch --with-colons --fingerprint | grep -qx "fpr:::::::::$KEY_FPR:" \
  || { echo "image: release key fingerprint is not $KEY_FPR" >&2; exit 1; }
status=$(GNUPGHOME=/work/gnupg gpg --batch --status-fd 1 --verify "$C/manifest.json.sig" "$C/manifest.json")
[[ $status == *"[GNUPG:] VALIDSIG $KEY_FPR "* ]] || { echo "image: the manifest is not signed by $KEY_FPR" >&2; exit 1; }
want=$(python3 -I -c 'import json, sys; print(json.load(open(sys.argv[1]))["platforms"]["linux-x64"]["checksum"])' "$C/manifest.json")
[[ $want == "$CLI_SHA" ]] || { echo "image: the signed manifest lists $want, the pin is $CLI_SHA" >&2; exit 1; }
curl -fsSL --retry 3 -o "$C/claude" "$REL/linux-x64/claude"
[[ $(sha256sum < "$C/claude" | cut -c1-64) == "$CLI_SHA" ]] || { echo "image: Claude Code binary is not the pin" >&2; exit 1; }

go build -trimpath -o build/zdi-mockapi tools/mockapi/main.go
python3 -I tools/make_home.py h1
SRT_PKG=$SRT_PKG bash tools/capture.sh h1 c1 || { cat capture-c1.log >&2; exit 1; }
KVER=$(ls /usr/lib/modules)
SRT_PKG=$SRT_PKG ZDI_CLAUDE_CLI=$C/claude ZDI_CODEX_DIR=$CODEX_DIR ZDI_NET_KVER=$KVER ZDI_IMAGE_SIZE=3000M \
  setpriv --no-new-privs python3 -I build_image.py repro h1 c1
echo "kernel $KVER sha256 $(sha256sum < "/usr/lib/modules/$KVER/vmlinuz" | cut -c1-64)"
echo "image sha256 $(cut -c1-64 repro.img.sha256)"
