import json, os, pathlib, subprocess, tempfile, time, unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
BIN = ROOT / "bin/tg-notify"
FAKES = {
    "curl": 'cat >"$FAKE/url"; printf "%s\\n" "$@" >>"$FAKE/sent"; cat "$FAKE/reply"',
    "ioreg": 'echo "  \\"HIDIdleTime\\" = $(cat "$FAKE/idle")000000000"',
    "security": 'case "$*" in add*) echo "$*" >"$FAKE/stored";; *tg-bot-token*) echo TOKEN;; '
                '*) cat "$FAKE/chat" 2>/dev/null;; esac',
}


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = pathlib.Path(tmp.name)
        for name, body in FAKES.items():
            f = self.dir / name
            f.write_text("#!/bin/bash\n" + body + "\n")
            f.chmod(0o755)
        self.put("idle", "999"); self.put("chat", "42"); self.put("reply", '{"ok":true}')
        self.tty = self.dir / "tty"
        self.tty.touch()
        self.touch_tty(-10)
        self.env = {**os.environ, "PATH": f"{self.dir}:{os.environ['PATH']}", "FAKE": str(self.dir),
                    "TG_NOTIFY_LOG": str(self.dir / "log"), "TG_NOTIFY_POLL_SECONDS": "0.1",
                    "TG_NOTIFY_TTY": str(self.tty), "TG_NOTIFY_MAX_WAIT": "2",
                    "TG_NOTIFY_STATE": str(self.dir / "state")}

    def put(self, name, text): (self.dir / name).write_text(text)
    def get(self, name):
        f = self.dir / name
        return f.read_text() if f.exists() else ""
    def touch_tty(self, offset):
        t = time.time() + offset
        os.utime(self.tty, (t, t))
    def run_bin(self, *args, stdin="", **env):
        return subprocess.run([str(BIN), *args], input=stdin, env={**self.env, **env},
                              capture_output=True, text=True, timeout=20)
    def hook(self, kind, **env):
        return self.run_bin("claude-hook", stdin=json.dumps(
            {"notification_type": kind, "message": "Claude needs your permission", "cwd": "/x/my-repo"}), **env)
