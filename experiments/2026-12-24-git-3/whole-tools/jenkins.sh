#!/bin/bash
# Existing tool: none found (searched GitHub and the web for a test of Jenkins with another default hash, 2026-12-24)
# A whole Jenkins with its git plugin, one job that checks out octocat/Hello-World: ./jenkins.sh   Needs Docker and the network.
set -eu
. "$(dirname "$0")/image.sh"
base=jenkins/jenkins:2.580.3-lts-jdk21@sha256:161ec15b027ea80911256552191034bf2aaede1aa39dd06ca1fef60d9b585be5
image jk-plain $base jenkins "" "" "RUN jenkins-plugin-cli --plugins git"
image jk-new $base jenkins sha256 "" "RUN jenkins-plugin-cli --plugins git"
chmod 755 "$work"
cat > "$work/job.groovy" <<'G'
import hudson.model.FreeStyleProject
import hudson.plugins.git.*
def job = jenkins.model.Jenkins.get().createProject(FreeStyleProject, "job")
job.scm = new GitSCM(GitSCM.createRepoList("https://github.com/octocat/Hello-World", null), [new BranchSpec("*/master")], null, null, [])
job.save()
job.scheduleBuild2(0)
G
printf '[init]\n\tdefaultObjectFormat = sha1\n' > "$work/gitconfig"; chmod 644 "$work/job.groovy" "$work/gitconfig"
arm() {   # name, image, then options of docker run
  local name=$1 image=$2 result=; shift 2
  docker run -d --name "jk-$name" -p 127.0.0.1:8080:8080 -e JAVA_OPTS=-Djenkins.install.runSetupWizard=false -v "$work/job.groovy:/usr/share/jenkins/ref/init.groovy.d/job.groovy:ro" "$@" "$image" >/dev/null
  for _ in $(seq 90); do
    result=$(curl -fsS -m 5 http://127.0.0.1:8080/job/job/lastBuild/api/json 2>/dev/null | python3 -I -c 'import json,sys; print(json.load(sys.stdin)["result"] or "")' 2>/dev/null || true)
    [ -z "$result" ] || break; sleep 2
  done
  curl -fsS http://127.0.0.1:8080/job/job/lastBuild/consoleText > "$work/$name.log" 2>&1 || docker logs "jk-$name" > "$work/$name.log" 2>&1
  local there=no; docker exec "jk-$name" test -f /var/jenkins_home/workspace/job/README && there=yes
  echo "RESULT jenkins | $name | ${result:-no result} | README there: $there | $(grep -m1 -oE '(fatal|error): .*' "$work/$name.log" || true)"
  echo "FORMAT jenkins | $name | $(docker exec "jk-$name" sh -c 'git -C /var/jenkins_home/workspace/job rev-parse --show-object-format' 2>&1 | tail -1)"
  echo "::group::log of $name"; cat "$work/$name.log"; echo "::endgroup::"
  echo "VERSIONS jenkins | $(docker exec "jk-$name" git --version) | git plugin $(docker exec "jk-$name" sh -c 'unzip -p /var/jenkins_home/plugins/git.jpi META-INF/MANIFEST.MF | grep -i ^Plugin-Version; unzip -p /var/jenkins_home/plugins/git-client.jpi META-INF/MANIFEST.MF | grep -i ^Plugin-Version' | tr -d '\r' | tr '\n' ' ')"
  docker stop -t 5 "jk-$name" >/dev/null
}
arm unchanged jk-plain
arm variable-sha256 jk-plain -e GIT_DEFAULT_HASH=sha256
arm new-default jk-new
arm new-default-variable-sha1 jk-new -e GIT_DEFAULT_HASH=sha1
arm new-default-config-sha1 jk-new -v "$work/gitconfig:/var/jenkins_home/.gitconfig:ro"
