# dirbrute

Threaded directory and file brute forcer for authorised web testing, Python standard library only.

## What it does

- Sends one request per wordlist entry, in parallel, and reports status code, response size and `Location` for anything that is not a plain 404.
- **Does not follow redirects**: a 301 or 302 is a finding you want to see, not something to hide behind a 200.
- Filters for the two kinds of noise: `--show 200,301,403` to look only at what matters, `--hide-status` and `--hide-size` to drop catch-all servers that answer 200 with the same page for every path.
- Custom headers (cookies, host overrides), extensions (`-x php,bak`), per-thread delay, JSON or file output.

## Requirements

Python 3.8 or newer. No third-party packages.

```bash
git clone https://github.com/Abdullahmamdouh17/dirbrute.git
cd dirbrute
python3 dirbrute.py --help
```

## Usage

```bash
# built-in 45-path wordlist against a host you are authorised to test
python3 dirbrute.py -u https://example.com

# own wordlist, extensions, only interesting codes, 30 threads
python3 dirbrute.py -u https://example.com -w common.txt -x php,bak,old -s 200,301,403 -t 30

# authenticated, quieter, saved as JSON
python3 dirbrute.py -u https://example.com -H 'Cookie: session=abc' --delay 0.2 -o found.json
```

| Flag | Meaning |
| --- | --- |
| `-u, --url` | target base URL (required) |
| `-w, --wordlist` | one path per line (default: built-in list) |
| `-x, --extensions` | comma separated, e.g. `php,html,bak` |
| `-t, --threads` | concurrent requests (default 20) |
| `-m, --method` | `GET` or `HEAD` |
| `-s, --show` | only these status codes |
| `--hide-status` | status codes to hide (default 404) |
| `--hide-size` | hide these body sizes, e.g. `0,1234` |
| `-H, --header` | extra header, repeatable |
| `--delay` | seconds to sleep per request |
| `-o, --output` | write findings to JSON |
| `--json` | print findings as JSON |

## Example run

Real output against a local lab server I built for the purpose (a target that answers with a mix of 200, 301, 401 and 403), 25 December 2026:

```console
$ python3 dirbrute.py -u http://127.0.0.1:8099 -t 10
[*] 45 requests, 10 threads, GET
[*] 45 requests, 10 threads, GET
[*] 9 findings out of 45 requests
403        9b  http://127.0.0.1:8099/admin
200       18b  http://127.0.0.1:8099/login
301        0b  http://127.0.0.1:8099/backup  ->  /backup/
200       40b  http://127.0.0.1:8099/.env
200       36b  http://127.0.0.1:8099/.git/config
401       24b  http://127.0.0.1:8099/api
401       24b  http://127.0.0.1:8099/api/v1
200       30b  http://127.0.0.1:8099/uploads
200       31b  http://127.0.0.1:8099/robots.txt
```

`/.env` and `/.git/config` coming back 200 with real bodies is exactly the finding this tool exists to surface, and the 301 on `/backup` is visible because redirects are not followed.

## How it works

Each wordlist entry becomes a URL, the URL list is mapped over a `ThreadPoolExecutor`, and each worker sends a `urllib` request through an opener with redirect handling disabled. Results are filtered, then printed in completion order and optionally written as JSON.

## Legal

Only run this against systems you own or have written permission to test. Directory brute forcing is noisy, gets logged, and is illegal against third parties in most jurisdictions.

## Licence

MIT, see [LICENSE](LICENSE).
