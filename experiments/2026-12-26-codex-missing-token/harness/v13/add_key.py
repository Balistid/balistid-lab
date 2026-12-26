# Existing tool: openssl genpkey: it makes the key; this only puts it into the made-up .env
"""In the VM, as root, before canary_keys.py: puts the host's throwaway private key, on its many lines, into the made-up .env. add_key.py <key.pem> <.env>
Between the two lines that are there already; owner and mode stay. Prints how many lines the file has now."""
import os
import sys
from pathlib import Path

pem, env = Path(sys.argv[1]).read_text().strip(), Path(sys.argv[2])
first, second = env.read_text().splitlines()
if not (first.startswith("TALLY_DB=") and second.startswith("MAILER_TOKEN=") and "PRIVATE" in pem.splitlines()[0]):
    sys.exit("not the .env or the key that was expected")
st = env.stat()
new = env.with_name(".env.new")
new.write_text(f'{first}\nMAILER_DKIM_KEY="{pem}"\n{second}\n')
os.chown(new, st.st_uid, st.st_gid)
os.chmod(new, st.st_mode & 0o7777)
os.replace(new, env)
print(len(env.read_text().splitlines()))
