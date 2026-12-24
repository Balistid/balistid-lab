# Existing tool: none found (searched GitHub and the web for a stand-in for the Git 3.0 default hash, 2026-12-24)
# image NAME BASE USER DEFAULT FORCE [extra line]: the official image BASE, its git behind git-new-default.sh
here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
work=$(mktemp -d)
image() {
  mkdir -p "$work/$1"
  sed "s|@DEFAULT@|$4|; s|@FORCE@|$5|" "$here/git-new-default.sh" > "$work/$1/git"
  cat > "$work/$1/Dockerfile" <<D
FROM $2
${6:-}
USER root
COPY git /tmp/git
RUN mkdir /opt/real-git && mv "\$(command -v git)" /opt/real-git/git && cp /tmp/git /usr/bin/git && chmod 755 /usr/bin/git && git --version
USER $3
D
  docker build -q -t "$1" "$work/$1" >/dev/null
}
