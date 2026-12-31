# TrapCheck

**Spot the trap before you install.** Checks a GitHub repo, AI skill or MCP server first.

[Türkçe](README.tr.md)

Many people now install AI tools from a link in a video. Some of those repos are fake copies, and some run commands on your computer during installation. This tool reads the repo first and tells you what to look at.

It is a first check, **not an antivirus and not a guarantee**.

## What you get

| Result | Meaning |
|---|---|
| 🟢 `TEMİZ GÖRÜNÜYOR` (looks clean) | No known dangerous pattern was found |
| 🟡 `DİKKAT` (careful) | Read the findings before you decide |
| 🔴 `KURMA` (do not install) | A serious pattern was found |

Each finding shows the file, the line and a short explanation. The reports are in Turkish.

## How to use it

You need Python 3.8 or newer. There is nothing else to install.

```
python tara.py owner/repo
python tara.py https://github.com/owner/repo
python tara.py path/to/folder
```

Add `--json` for machine-readable output. GitHub allows 60 anonymous requests per hour; set `GITHUB_TOKEN` if you need more.

## What it checks

- **Source:** the age of the repo and the owner's account, unusual star growth, forks, and more popular repos with the same name
- **Dangerous patterns:** scripts that are downloaded and run directly, access to SSH keys or browser passwords, sending data out, turning off Windows Defender
- **Hidden instructions for AI:** text in Markdown files that tells an AI assistant to do something without the user knowing
- **Automatic actions:** npm install scripts, `setup.py`, Claude Code hooks, MCP start commands
- **Dependencies:** known malicious or vulnerable packages, from [OSV.dev](https://osv.dev)
- **Fake download pages:** password-protected archives and hidden download links

It downloads the repo as a zip file and reads it as text. **It never runs the code it scans.** If SkillSpector or ClamAV is installed on your computer, it also runs them on the downloaded files.

## Use it as a gate in Claude Code (optional)

`hook.py` runs the scan before commands like `git clone`. It blocks `KURMA`, asks you about `DİKKAT`, and stays quiet when nothing is found. Add this to `.claude/settings.json`:

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Bash|PowerShell",
        "hooks": [
          { "type": "command", "command": "python /path/to/trapcheck/hook.py", "timeout": 180 }
        ]
      }
    ]
  }
}
```

## Limits

- It looks for known patterns, so a new kind of attack can pass.
- It reads only the default branch. It does not read release files, very large files, or the `dist`, `build` and `node_modules` folders.
- The gate only sees GitHub addresses. It does not check a normal `pip install package` command.
- Security tools can get a false alarm, because they contain attack patterns as text. **This repo also gets `KURMA` when it scans itself**, for the same reason.

## What I learned

An earlier version said "looks clean" for two fake repos. The code was harmless; the trap was in the README, which linked to a password-protected download outside GitHub. I added a rule for that and a test, so the same mistake does not come back.

The hard part was not finding dangerous patterns. It was reducing false alarms without letting real problems hide behind the same exceptions. That is why many tests try to trick the tool, for example with a data stealer named `security_check.py`.

## Tests

```
python -m unittest discover -s tests
```

The tests work without internet. The suspicious samples are written to a temporary folder, scanned as text and deleted. They are never run.

## About

I decided what the tool should check and when it should warn. The code was written with an AI assistant (Claude).

Mehmet Akif Kara · [LinkedIn](https://www.linkedin.com/in/mehmet-akif-kara)
