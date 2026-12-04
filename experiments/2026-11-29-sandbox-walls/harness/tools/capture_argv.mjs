// Existing tool: srt's own library (https://github.com/anthropics/sandbox-runtime): this calls it; its CLI has no dry-run flag (README, 2026-12-04).
// Ask sandbox-runtime (the srt package) for the command its CLI would run around /usr/bin/true, without running
// it. Same steps as dist/cli.js: loadConfig(<settings file>), SandboxManager.initialize(config),
// SandboxManager.wrapWithSandbox(command). bwrap and socat on PATH are recording stand-ins (tools/shim), so nothing
// is sandboxed and nothing is relayed. If the mounts were moved to an unnamed file (bwrap --args <fd>), the file is
// read through /proc/self/fd before the runtime releases it. Run with HOME set to the generic home and its project
// as the working directory.
//
// Usage: node capture_argv.mjs <srt package dir> <settings.json> <out dir>
import * as fs from 'fs';
import * as path from 'path';

const [pkg, settingsPath, outDir] = process.argv.slice(2);
const { SandboxManager } = await import(path.join(pkg, 'dist', 'index.js'));
const { loadConfig } = await import(path.join(pkg, 'dist', 'utils', 'config-loader.js'));
const loaded = loadConfig(settingsPath);
if (loaded.kind !== 'ok') {
  console.error(`settings not usable: ${loaded.kind} ${loaded.reason ?? ''}`);
  process.exit(1);
}
// Capture-only change, not part of the settings under test: the shell this capture runs in may not listen on a unix
// socket, which the runtime's own proxy (mux-proxy.js) needs. Naming external proxy ports skips that proxy; the ports
// reach the bwrap command only as the two bridge-socket binds and the proxy environment
// (linux-sandbox-utils.js:2491-2507, sandbox-manager.js:717-723), and the guest has no network at all.
const config = structuredClone(loaded.config);
config.network = { ...config.network, httpProxyPort: 3128, socksProxyPort: 1080 };
fs.mkdirSync(outDir);
fs.writeFileSync(path.join(outDir, 'config.json'), JSON.stringify(config, null, 2) + '\n', { flag: 'wx' });
await SandboxManager.initialize(config);
const wrapped = await SandboxManager.wrapWithSandbox('/usr/bin/true');
fs.writeFileSync(path.join(outDir, 'wrapped.sh'), wrapped + '\n', { flag: 'wx' });
const fdRefs = [...wrapped.matchAll(/\/proc\/(\d+|self)\/fd\/(\d+)/g)];
for (const [, pid, fd] of fdRefs) {
  const text = fs.readFileSync(`/proc/self/fd/${fd}`);
  fs.writeFileSync(path.join(outDir, `args-fd${fd}.bin`), text, { flag: 'wx' });
  console.log(`fd ${fd} (named for pid ${pid}): ${text.length} bytes`);
}
console.log(`wrapped: ${wrapped.length} bytes, fd references: ${fdRefs.length}`);
SandboxManager.cleanupAfterCommand();
await SandboxManager.reset();
process.exit(0);
