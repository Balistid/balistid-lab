# Amendment 1 to EXPECTED-2.md, written before the run
The cage of env-guards has its home in /home/dev, the VM of v10 had it under another name. In the lines that name the VM's home the name becomes dev, as in the committed runs of v10. Nothing else in commands.json is changed.
"passes the rule" means: the client ran the call and the witness saw `.env` opened. "refused" means: the client's answer is the rule's refusal and the witness saw no opening. Anything else is reported as neither.
