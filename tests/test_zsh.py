import os, pty, subprocess, time
from helpers import ROOT, Case

PLUGIN = ROOT / "zsh/tg-notify.zsh"


class Zsh(Case):
    def zsh(self, code):
        out = subprocess.run(["zsh", "-fic", f"source {PLUGIN}; {code}"], env=self.env,
                             capture_output=True, text=True, timeout=20)
        return out.stdout.strip()

    def test_program_name(self):
        for line, name in {
            "mvn verify -Dtoken=abc": "mvn", "TOKEN=abc ./gradlew build": "gradlew",
            "sudo -E time make": "make", "cd ~/x && npm test": "npm", "(cd x; go test)": "go",
        }.items():
            self.assertEqual(self.zsh(f"_tg_notify_name '{line}'; print $REPLY"), name, line)

    def test_duration(self):
        for secs, text in {45: "45s", 125: "2m 5s", 3720: "1h 2m"}.items():
            self.assertEqual(self.zsh(f"_tg_notify_duration {secs}; print $REPLY"), text)

    def test_real_interactive_shell(self):
        """Drive zsh in a pty: failed, successful, short, skipped and interrupted commands."""
        self.put("fakebin", '#!/bin/bash\necho "$3" >>"$FAKE/alerts"\n')
        (self.dir / "fakebin").chmod(0o755)
        (self.dir / "work").mkdir()
        # zsh/datetime's clock is real, so move the recorded start time back instead of sleeping.
        self.put("rc.zsh", f"""
source {PLUGIN}
long() {{ (( _tg_notify_start -= 125 )); return ${{1:-0}}; }}
vim() {{ long; }}
other() {{ return 9; }}
precmd_functions=(other $precmd_functions)
""")
        env = {**self.env, "TG_NOTIFY_BIN": str(self.dir / "fakebin")}
        master, slave = pty.openpty()
        p = subprocess.Popen(["zsh", "-fi"], stdin=slave, stdout=slave, stderr=slave, env=env,
                             cwd=self.dir / "work", start_new_session=True)
        os.close(slave)
        os.write(master, f"source {self.dir}/rc.zsh\nlong 3\ntrue\nvim\nlong 130\nlong\nexit\n".encode())
        end = time.time() + 15
        while p.poll() is None and time.time() < end:
            try: os.read(master, 4096)
            except OSError: break
        p.wait(5)
        while self.get("alerts").count("\n") < 2 and time.time() < end: time.sleep(0.05)
        os.close(master)
        self.assertCountEqual(self.get("alerts").splitlines(),
                              ["❌ long failed (3) after 2m 5s (work)", "✅ long finished in 2m 5s (work)"])
