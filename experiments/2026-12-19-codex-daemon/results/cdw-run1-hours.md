daemon start 1797684208, stop 1797714327: 8.37 h

| hour after start | connections per name | kB down |
|---|---|---|
| 0 | ab.chatgpt.com 28, api.github.com 1, chatgpt.com 1, codeload.github.com 1, releases.openai.com 2 | 302 |
| 1 | ab.chatgpt.com 28, chatgpt.com 1, releases.openai.com 2 | 284 |
| 2 | ab.chatgpt.com 26, chatgpt.com 1, releases.openai.com 2 | 274 |
| 3 | ab.chatgpt.com 30, chatgpt.com 1, releases.openai.com 2 | 295 |
| 4 | ab.chatgpt.com 26, chatgpt.com 1, releases.openai.com 2 | 275 |
| 5 | ab.chatgpt.com 26, chatgpt.com 1, releases.openai.com 2 | 273 |
| 6 | ab.chatgpt.com 30, chatgpt.com 1, releases.openai.com 2 | 296 |
| 7 | ab.chatgpt.com 26, chatgpt.com 1, releases.openai.com 2 | 272 |
| 8 | ab.chatgpt.com 10, chatgpt.com 1, releases.openai.com 2 | 182 |

ab.chatgpt.com: 230 connections, 115 contacts (connections less than a minute apart merged), median gap 4.0 min, min 2.0, max 6.0

releases.openai.com: 18 connections, 9 contacts (connections less than a minute apart merged), median gap 60.2 min, min 60.2, max 60.2

chatgpt.com: 9 connections, 9 contacts (connections less than a minute apart merged), median gap 60.2 min, min 60.2, max 60.2

sample lines with an owned socket to the proxy, by process: {'daemon': 2606, 'updater': 259}

updater from daemon start: 3072 samples over 8.53 h, CPU 0.335 % of one core, RSS median 113 MB (min 97, max 114)

updater from 30 min after it: 2892 samples over 8.03 h, CPU 0.299 % of one core, RSS median 113 MB (min 113, max 114)
