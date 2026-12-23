# The lines that were run again
- [EXPECTED-2.md](EXPECTED-2.md) and [AMENDMENT-1.md](AMENDMENT-1.md): what was expected, both locked before the run.
- [LOCKED.sha256](LOCKED.sha256): the sums of that lock. For `commands.json` it is the sum of the file before amendment 1.
- [commands.json](commands.json): the file that ran, made from the locked one as amendment 1 says. In three lines, `c-rule-02-as-run`, `c-rule-02-plain` and `c-rule-34-refused`,
  the VM's home was named `u` and is now named `dev`. Its own sum is `01d5eda5862a6710a90fa30bb39213af8a07d88d44e467b13ead6368634f896d`.

The repository takes no home path but dev's, so the locked file is not here. This gives it back and prints its sum, `fa6d17d4...`:

```
python3 -I -c 'import hashlib; t = open("commands.json").read().replace("/home/dev/", "/home/" + "u/").replace("-home-dev-", "-home-" + "u-"); print(hashlib.sha256(t.encode()).hexdigest())'
```
